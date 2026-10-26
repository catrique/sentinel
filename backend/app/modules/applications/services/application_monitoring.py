from dataclasses import replace
from datetime import datetime, timedelta, timezone

from app.core.state_store import StateStore
from app.core.reporting_time import today as reporting_today
from app.modules.applications.entities.application import ApplicationDefinition
from app.modules.applications.queries.application_schema import (
    ApplicationDetail,
    ApplicationEndpoint,
    ApplicationError,
    ApplicationErrors,
    ApplicationHttpCoverage,
    ApplicationHttpTelemetry,
    ApplicationLastAccess,
    ApplicationLatency,
    ApplicationProcess,
    ApplicationRecentAccess,
    ApplicationSummary,
    ApplicationReason,
    ApplicationSection,
    ApplicationDetailsSections,
    MonitoringCoverage,
    ApplicationStatus,
    RequestTelemetryStatus,
    TrafficStatus,
)
from app.modules.applications.services.application_process_metrics_sampler import (
    ApplicationProcessMetricsSampler,
    ProcessMetricsSnapshot,
)
from app.modules.applications.services.application_registry import ApplicationRegistry
from app.modules.applications.services.runtime.process_runtime import (
    ProcessRuntime,
    ProcessSnapshot,
    ProcessStatus,
    RuntimeSnapshot,
)
from app.modules.requests.entities.request_event import RequestEvent
from app.modules.requests.repositories.nginx_access_log_repository import (
    NginxAccessLogRepository,
    RepositorySnapshot,
)
from app.modules.requests.services.request_statistics import RequestStatistics
from app.modules.requests.services.nginx_log_sampler import source_set_id
from app.modules.applications.services.usage_kind import usage_kind


class ApplicationMonitoringService:
    def __init__(
        self,
        registry: ApplicationRegistry,
        pm2_runtime: ProcessRuntime,
        process_metrics_sampler: ApplicationProcessMetricsSampler,
        requests_repository: NginxAccessLogRepository,
        state_store: StateStore | None = None,
    ) -> None:
        self.registry = registry
        self.pm2_runtime = pm2_runtime
        self.process_metrics_sampler = process_metrics_sampler
        self.requests_repository = requests_repository
        self.state_store = state_store

    def list_applications(self) -> list[ApplicationSummary]:
        applications = tuple(item for item in self.registry.list() if item.type == 'application')
        runtime = self._runtime_snapshot(applications)
        process_metrics = self.process_metrics_sampler.snapshot()
        requests = (
            self.requests_repository.current()
            if hasattr(self.requests_repository, 'current')
            else self.requests_repository.refresh()
        )
        return [
            self._summary(application, runtime, process_metrics, requests)
            for application in applications
        ]

    def get_application(self, application_id: str) -> ApplicationDetail | None:
        application = self.registry.get(application_id)
        if application is None:
            return None
        runtime = self._runtime_snapshot((application,))
        process_metrics = self.process_metrics_sampler.snapshot()
        requests = (
            self.requests_repository.current()
            if hasattr(self.requests_repository, 'current')
            else self.requests_repository.refresh()
        )
        summary = self._summary(application, runtime, process_metrics, requests)
        processes, manager = self._application_processes(
            application,
            runtime,
            process_metrics,
        )
        events = (
            self._events_for(application.id, requests.events)
            if requests.telemetry_active
            else ()
        )
        endpoints = RequestStatistics.endpoint_statistics(
            events,
            period='24h',
            application_id=application.id,
            limit=50,
            sort='requests',
        )
        slowest_endpoints = RequestStatistics.endpoint_statistics(
            events,
            period='24h',
            application_id=application.id,
            limit=20,
            sort='p95',
        )
        errors = RequestStatistics.errors(
            events,
            period='24h',
            application_id=application.id,
            limit=20,
        )
        recent_accesses = RequestStatistics.recent(
            events,
            application_id=application.id,
            method=None,
            status=None,
            ip=None,
            path=None,
            limit=20,
        )
        uptimes = [
            process.uptime_seconds
            for process in processes
            if process.status == 'online' and process.uptime_seconds is not None
        ]
        summary_payload = summary.model_dump()
        if self.state_store:
            summary_payload['daily_requests'] = self._daily_usage_chart(
                requests, self.state_store.daily_usage(application.id, 30), self.state_store,
            )
        utilization_periods = {}
        if self.state_store:
            for days in (1, 7, 30):
                metrics = self.state_store.usage_by_application(days, {application.id}).get(application.id, {
                    'raw_requests': 0, 'requests': 0, 'technical_excluded': 0,
                    'active_days': 0, 'reach_estimate': None, 'reach_source': 'unavailable',
                })
                coverage = self.state_store.telemetry_observation_coverage(
                    days, source_set=source_set_id(requests))
                if (metrics['requests'] == 0 and coverage['sufficient']
                        and requests.state in {'available', 'empty'} and summary.last_access_at
                        and 'nginx' in application.sources and application.correlation_confidence >= 0.85):
                    metrics['reach_estimate'] = 0
                utilization_periods[str(days)] = {**metrics, 'coverage': coverage, 'source_state': requests.state}
        return ApplicationDetail(
            **summary_payload,
            utilization_periods=utilization_periods,
            process_manager=manager,
            processes=[ApplicationProcess(**self._process_dict(item)) for item in processes],
            uptime_seconds=min(uptimes) if uptimes else None,
            latency=ApplicationLatency(
                average_ms=summary.average_ms,
                p90_ms=summary.p90_ms,
                p95_ms=summary.p95_ms,
                p99_ms=summary.p99_ms,
            ),
            errors=ApplicationErrors(
                client_errors=summary.client_errors,
                server_errors=summary.server_errors,
                error_rate_percent=summary.error_rate_percent,
            ),
            http=ApplicationHttpTelemetry(
                status=summary.request_telemetry_status,
                requests_today=summary.requests_today,
                requests_last_hour=summary.requests_last_hour,
                unique_ips_today=summary.unique_ips_today,
                last_access=ApplicationLastAccess(
                    timestamp=summary.last_access_at,
                    client_ip=summary.last_access_ip,
                ),
                latency=ApplicationLatency(
                    average_ms=summary.average_ms,
                    p90_ms=summary.p90_ms,
                    p95_ms=summary.p95_ms,
                    p99_ms=summary.p99_ms,
                ),
                errors=ApplicationErrors(
                    client_errors=summary.client_errors,
                    server_errors=summary.server_errors,
                    error_rate_percent=summary.error_rate_percent,
                ),
                coverage=ApplicationHttpCoverage(
                    coverage_from=summary.request_coverage_from,
                    coverage_to=summary.request_coverage_to,
                    events_loaded=summary.request_events_loaded,
                    partial=summary.request_coverage_truncated,
                ),
            ),
            recent_accesses=[
                ApplicationRecentAccess(
                    timestamp=item['timestamp'],
                    client_ip=item['ip'],
                    method=item['method'],
                    endpoint=item['path'],
                    status=item['status'],
                    latency_ms=item['latency_ms'],
                )
                for item in recent_accesses
            ],
            endpoints=[ApplicationEndpoint(**self._endpoint_dict(item)) for item in endpoints],
            slowest_endpoints=[
                ApplicationEndpoint(**self._endpoint_dict(item))
                for item in slowest_endpoints
            ],
            top_errors=[ApplicationError(**self._error_dict(item)) for item in errors],
            sections=self._detail_sections(
                summary, processes, manager, events, endpoints, errors, recent_accesses,
            ),
        )

    def _summary(
        self,
        application: ApplicationDefinition,
        runtime: RuntimeSnapshot,
        process_metrics: dict[int, ProcessMetricsSnapshot],
        requests: RepositorySnapshot,
    ) -> ApplicationSummary:
        processes, _manager = self._application_processes(
            application,
            runtime,
            process_metrics,
        )
        runtime_status = self._runtime_status(application, runtime, processes)
        telemetry_status = self._request_telemetry_status(requests)
        events = (
            self._events_for(application.id, requests.events)
            if requests.telemetry_active
            else ()
        )
        statistics = (
            RequestStatistics.application_telemetry(events)
            if requests.telemetry_active
            else RequestStatistics.unavailable_application_telemetry()
        )
        latency = statistics['latency']
        daily = self.state_store.daily(application.id, 30) if self.state_store else []
        last_access = statistics['last_access_at']
        if self.state_store and (stored_last := self.state_store.last_access(application.id)):
            last_access = max(last_access, stored_last) if last_access else stored_last
        now_utc = datetime.now(timezone.utc)
        last_24h_start = now_utc - timedelta(hours=24)
        today = reporting_today()
        week_start = (datetime.fromisoformat(today).date() - timedelta(days=6)).isoformat()
        weekly = [row for row in daily if row['day'] >= week_start]
        today_aggregate = next((row for row in daily if row['day'] == today), None)
        today_requests = today_aggregate['raw_requests'] if today_aggregate else (0 if requests.telemetry_active else None)
        today_client_errors = today_aggregate['http_4xx'] if today_aggregate else (0 if requests.telemetry_active else None)
        today_server_errors = today_aggregate['http_5xx'] if today_aggregate else (0 if requests.telemetry_active else None)
        today_average_ms = (
            round(today_aggregate['latency_total_ms'] / today_aggregate['latency_count'], 2)
            if today_aggregate and today_aggregate['latency_count'] else None
        )
        cpu_values = [
            process.cpu_percent
            for process in processes
            if process.cpu_percent is not None
        ]
        memory_values = [
            process.memory_bytes
            for process in processes
            if process.memory_bytes is not None
        ]
        runtime_available = application.runtime is not None and runtime.providers.get(
            application.runtime.type, runtime.availability
        ) != 'unavailable'
        http_available = requests.telemetry_active
        reasons = self._reasons(application, runtime, requests, processes, events)
        runtime_state = (
            runtime_status if runtime_available else
            'not_detected' if application.runtime is None else 'unavailable'
        )
        correlation = application.correlation_state
        coverage_state = (
            'not_monitored' if application.type in {'static_pattern', 'technical_pattern', 'unknown'}
            else 'full' if runtime_available and http_available and correlation in {'full', 'fully_correlated'}
            else 'runtime_only' if runtime_available and not http_available
            else 'http_only' if not runtime_available and http_available
            else 'partial' if runtime_available or http_available
            else 'unavailable'
        )
        overall = (
            'not_monitored' if coverage_state == 'not_monitored'
            else 'offline' if runtime_status == 'offline' and runtime_available
            else 'online' if runtime_status == 'online' and coverage_state == 'full'
            else 'degraded' if runtime_status in {'degraded', 'offline'} and runtime_available
            else 'partial'
        )
        route = next((r for r in application.routes if r and not r.startswith(('~', '^'))), None)
        display_name = application.display_name or application.name.replace('-', ' ').replace('_', ' ').title()
        return ApplicationSummary(
            id=application.id,
            name=application.name,
            display_name=display_name,
            raw_name=application.raw_name or application.name,
            type=application.type,
            usage_kind=usage_kind(application),
            discovery_source=', '.join(application.sources) or 'unknown',
            correlation_confidence=application.correlation_confidence,
            correlation_state=correlation,
            overall_status=overall,
            host_id=self.state_store.host_id() if self.state_store else None,
            host=application.domains[0] if application.domains else None,
            base_route=route,
            domains=list(application.domains),
            routes=list(application.routes),
            sources=list(application.sources),
            status=runtime_status,
            runtime_status=runtime_state,
            traffic_status=self._traffic_status(requests, last_access),
            request_telemetry_status=telemetry_status,
            http_telemetry_status=telemetry_status,
            monitoring_coverage=MonitoringCoverage(
                state=coverage_state, runtime=runtime_available, http_telemetry=http_available,
                latency=http_available and any(event.request_time is not None for event in events), errors=http_available,
                availability_history=self.state_store is not None,
            ),
            reasons=reasons,
            short_reason=reasons[0].message if reasons else 'Monitoramento operacional.',
            detailed_reason='; '.join(reason.message for reason in reasons) if reasons else 'Aplicação correlacionada e fontes de monitoramento disponíveis.',
            cpu_percent=round(sum(cpu_values), 2) if cpu_values else None,
            memory_bytes=sum(memory_values) if memory_values else None,
            cpu=round(sum(cpu_values), 2) if cpu_values else None,
            ram=sum(memory_values) if memory_values else None,
            requests_today=today_requests if self.state_store else statistics['requests_today'],
            requests_last_hour=statistics['requests_last_hour'],
            requests_last_7_days=(sum(row['raw_requests'] for row in weekly)
                                  if weekly or requests.telemetry_active else None),
            requests_7d=(sum(row['raw_requests'] for row in weekly)
                         if weekly or requests.telemetry_active else None),
            requests_30d=(sum(row['raw_requests'] for row in daily)
                          if daily or requests.telemetry_active else None),
            requests_last_24_hours=(sum(last_24h_start <= event.timestamp <= now_utc
                                        for event in events)
                                    if requests.telemetry_active and not requests.truncated
                                    and requests.coverage_start is not None
                                    and requests.coverage_start <= last_24h_start
                                    else None),
            popularity_requests_last_7_days=(sum(row['popularity_requests'] for row in weekly)
                                              if weekly or requests.telemetry_active else None),
            daily_requests=(self._daily_usage_chart(
                requests, self.state_store.daily_usage(application.id, 30), self.state_store,
            ) if self.state_store else []),
            unique_ips_today=statistics['unique_ips_today'],
            average_ms=today_average_ms if self.state_store else latency['average_ms'],
            p90_ms=latency['p90_ms'],
            p95_ms=latency['p95_ms'],
            p95=latency['p95_ms'],
            p99_ms=latency['p99_ms'],
            client_errors=today_client_errors if self.state_store else statistics['status_4xx'],
            server_errors=today_server_errors if self.state_store else statistics['status_5xx'],
            errors_5xx=today_server_errors if self.state_store else statistics['status_5xx'],
            error_rate_percent=(
                round((today_client_errors + today_server_errors) / today_requests * 100, 2)
                if today_requests and today_client_errors is not None and today_server_errors is not None
                else 0 if today_requests == 0 else None
            ) if self.state_store else statistics['error_rate_percent'],
            restart_count=sum(process.restart_count for process in processes),
            restarts=sum(process.restart_count for process in processes),
            last_access_at=last_access,
            last_access_ip=statistics['last_access_ip'],
            request_coverage_from=requests.coverage_start,
            request_coverage_to=requests.coverage_end,
            request_events_loaded=len(requests.events),
            request_coverage_truncated=requests.truncated,
            last_start_at=max(
                (process.last_start_at for process in processes if process.last_start_at),
                default=None,
            ),
            last_publication_at=self._last_publication(application),
        )

    def _application_processes(
        self,
        application: ApplicationDefinition,
        runtime: RuntimeSnapshot,
        process_metrics: dict[int, ProcessMetricsSnapshot],
    ) -> tuple[tuple[ProcessSnapshot, ...], str | None]:
        definition = application.runtime
        if definition is None:
            return (), None
        availability = runtime.providers.get(definition.type, runtime.availability)
        if availability == 'unavailable':
            return (
                tuple(self._missing_process(name, 'unavailable') for name in definition.process_names),
                definition.type,
            )
        selected: list[ProcessSnapshot] = []
        for name in definition.process_names:
            matches = [
                process for process in runtime.processes
                if process.name == name
                and (definition.type == 'mixed' or process.manager == definition.type)
            ]
            selected.extend(
                self._with_process_metrics(process, process_metrics)
                for process in matches
            )
            if not matches:
                selected.append(self._missing_process(name, 'not_found'))
        return tuple(selected), definition.type

    @staticmethod
    def _with_process_metrics(
        process: ProcessSnapshot,
        metrics: dict[int, ProcessMetricsSnapshot],
    ) -> ProcessSnapshot:
        sampled = metrics.get(process.pid) if process.pid is not None else None
        if process.status != 'online' or sampled is None:
            return replace(process, cpu_percent=None, memory_bytes=None)
        return replace(
            process,
            cpu_percent=sampled.cpu_percent,
            memory_bytes=sampled.memory_bytes,
        )

    @staticmethod
    def _runtime_status(
        application: ApplicationDefinition,
        runtime: RuntimeSnapshot,
        processes: tuple[ProcessSnapshot, ...],
    ) -> ApplicationStatus:
        if application.runtime is None:
            return 'unknown'
        if runtime.providers.get(application.runtime.type, runtime.availability) == 'unavailable':
            return 'unknown'
        online = sum(process.status == 'online' for process in processes)
        if online == len(processes) and processes:
            return 'online'
        if online:
            return 'degraded'
        return 'offline'

    @staticmethod
    def _reasons(application, runtime, requests, processes, events) -> list[ApplicationReason]:
        reasons: list[ApplicationReason] = []
        if application.type in {'technical_pattern', 'static_pattern'}:
            reasons.append(ApplicationReason(
                code='discovered_from_pattern_only',
                message='Item técnico descoberto apenas por um padrão Nginx; não foi identificado como aplicação.',
            ))
        if application.type == 'orphan_route' or (
            (application.routes or application.domains)
            and application.correlation_state not in {'full', 'fully_correlated'}
        ):
            reasons.append(ApplicationReason(
                code='correlation_failed' if application.type == 'orphan_route' else 'partial_correlation',
                message='Rota e runtime não puderam ser associados com confiança suficiente.',
            ))
        if application.runtime is None:
            reasons.append(ApplicationReason(code='no_runtime_detected', message='Nenhum processo ou serviço foi associado.'))
        elif runtime.providers.get(application.runtime.type, runtime.availability) == 'unavailable':
            reasons.append(ApplicationReason(code=f"{application.runtime.type}_unavailable", message=f"Fonte de runtime {application.runtime.type} indisponível."))
        elif processes and not any(p.status == 'online' for p in processes):
            reasons.append(ApplicationReason(code='runtime_offline', message='Runtime associado, mas nenhum processo está online.'))
        state_reasons = {
            'inaccessible': ('nginx_permission_denied', 'Sem permissão para ler os logs Nginx configurados.'),
            'missing': ('nginx_log_unavailable', 'Arquivo de log Nginx configurado não foi encontrado.'),
            'disabled': ('nginx_disabled', 'Coleta dos logs Nginx está desabilitada.'),
            'not_configured': ('nginx_not_configured', 'Nenhuma origem de log Nginx foi configurada ou descoberta.'),
            'pending': ('nginx_pending', 'A coleta dos logs Nginx ainda não executou.'),
            'storage_error': ('telemetry_storage_error', 'Falha ao persistir os checkpoints da telemetria HTTP.'),
        }
        failed_source = next((state for state in requests.source_states if state in state_reasons), None)
        code_message = state_reasons.get(failed_source or requests.state)
        if code_message:
            reasons.append(ApplicationReason(code=code_message[0], message=code_message[1]))
        elif requests.telemetry_active and not events:
            reasons.append(ApplicationReason(code='no_http_events', message='Telemetria disponível, sem eventos HTTP para esta aplicação no período carregado.'))
        return reasons

    @staticmethod
    def _daily_usage_chart(requests, daily_rows, state_store, days: int = 30):
        coverage = state_store.daily_telemetry_coverage(days, source_set=source_set_id(requests))
        by_day = {row['day']: row for row in daily_rows}
        result = []
        for day, daily_coverage in coverage.items():
            row = by_day.get(day)
            state = daily_coverage['state']
            if row and state == 'none':
                state = 'partial'
            present = state != 'none'
            result.append({
                'day': day,
                'raw_requests': row['raw_requests'] if row and present else 0 if present else None,
                'popularity_requests': row['popularity_requests'] if row and present else 0 if present else None,
                'http_4xx': row['http_4xx'] if row and present else 0 if present else None,
                'http_5xx': row['http_5xx'] if row and present else 0 if present else None,
                'reach_estimate': row.get('reach_estimate') if row else None,
                'technical_excluded': row.get('technical_excluded') if row and present else 0 if present else None,
                'coverage_state': state,
                'coverage_ratio': daily_coverage['coverage_ratio'],
            })
        return result

    @staticmethod
    def _detail_sections(summary, processes, manager, events, endpoints, errors, recent):
        http_ok = summary.http_telemetry_status == 'active'
        telemetry_reason = summary.reasons[-1] if summary.reasons else None
        runtime_ok = summary.monitoring_coverage.runtime
        runtime_reason = next((r for r in summary.reasons if r.code in {
            'no_runtime_detected', 'pm2_unavailable', 'docker_unavailable', 'systemd_unavailable',
            'runtime_offline', 'partial_correlation', 'correlation_failed',
        }), None)
        def section(available, reason=None, data=None, empty_code=None, empty_message=None):
            return ApplicationSection(
                available=available,
                reason_code=reason.code if reason else (empty_code if not available else None),
                reason_message=reason.message if reason else (empty_message if not available else None),
                data=data,
            )
        latency_data = {'average_ms': summary.average_ms, 'p90_ms': summary.p90_ms,
                        'p95_ms': summary.p95_ms, 'p99_ms': summary.p99_ms}
        return ApplicationDetailsSections(
            summary=section(True, data=summary.model_dump(mode='json')),
            runtime=section(runtime_ok, runtime_reason, {'manager': manager, 'processes': [ApplicationMonitoringService._process_dict(p) for p in processes]}, 'no_runtime_detected', 'Nenhum runtime foi associado.'),
            http_telemetry=section(http_ok, telemetry_reason, {'status': summary.http_telemetry_status, 'requests_today': summary.requests_today, 'requests_7d': summary.requests_7d, 'last_access_at': summary.last_access_at, 'events_loaded': summary.request_events_loaded}, 'nginx_log_unavailable', 'Telemetria HTTP indisponível.'),
            latency=section(http_ok and bool(events), telemetry_reason if not http_ok else None, latency_data, 'no_http_events', 'Ainda não há eventos para calcular latência.'),
            endpoints=section(http_ok and bool(events), telemetry_reason if not http_ok else None, [ApplicationMonitoringService._endpoint_dict(i) for i in endpoints], 'no_http_events', 'Ainda não há eventos HTTP por endpoint.'),
            errors=section(http_ok, telemetry_reason, {'items': [ApplicationMonitoringService._error_dict(i) for i in errors], 'errors_5xx': summary.errors_5xx}, 'nginx_log_unavailable', 'Telemetria HTTP indisponível.'),
            recent_accesses=section(http_ok and bool(events), telemetry_reason if not http_ok else None, recent, 'no_http_events', 'Ainda não há acessos recentes.'),
        )

    @staticmethod
    def _traffic_status(
        requests: RepositorySnapshot, last_access: datetime | None
    ) -> TrafficStatus:
        if not requests.telemetry_active:
            return 'unavailable'
        if last_access and last_access >= datetime.now(timezone.utc) - timedelta(hours=1):
            return 'active'
        return 'idle'

    @staticmethod
    def _request_telemetry_status(
        requests: RepositorySnapshot,
    ) -> RequestTelemetryStatus:
        return {
            'available': 'active',
            'empty': 'active',
            'partial': 'active',
            'pending': 'unavailable',
            'storage_error': 'unavailable',
            'disabled': 'disabled',
            'not_configured': 'not_configured',
            'missing': 'unavailable',
            'inaccessible': 'unavailable',
            'invalid_format': 'unavailable',
        }[requests.state]

    @staticmethod
    def _events_for(
        application_id: str, events: tuple[RequestEvent, ...]
    ) -> tuple[RequestEvent, ...]:
        return tuple(event for event in events if event.application_id == application_id)

    @staticmethod
    def _missing_process(name: str, status: ProcessStatus) -> ProcessSnapshot:
        return ProcessSnapshot(name, None, status, None, None, None, 0, None)

    def _runtime_snapshot(
        self, applications: tuple[ApplicationDefinition, ...]
    ) -> RuntimeSnapshot:
        if any(
            application.runtime is not None
            for application in applications
        ):
            return (self.pm2_runtime.current() if hasattr(self.pm2_runtime, 'current')
                    else self.pm2_runtime.snapshot())
        return RuntimeSnapshot('pm2', 'unavailable', ())

    @staticmethod
    def _last_publication(application: ApplicationDefinition) -> datetime | None:
        if application.deployment is None:
            return None
        timestamps: list[datetime] = []
        for path in application.deployment.paths:
            try:
                if path.is_dir():
                    timestamps.append(datetime.fromtimestamp(path.stat().st_mtime, timezone.utc))
            except (OSError, ValueError):
                continue
        # Estimate only: configured publication directory mtime, never a deploy event.
        return max(timestamps, default=None)

    @staticmethod
    def _process_dict(process: ProcessSnapshot) -> dict:
        return {
            'name': process.name,
            'pid': process.pid,
            'status': process.status,
            'cpu_percent': process.cpu_percent,
            'memory_bytes': process.memory_bytes,
            'uptime_seconds': process.uptime_seconds,
            'restart_count': process.restart_count,
            'last_start_at': process.last_start_at,
        }

    @staticmethod
    def _endpoint_dict(item: dict) -> dict:
        return {
            key: item[key]
            for key in (
                'method', 'endpoint', 'requests', 'average_ms', 'p90_ms', 'p95_ms',
                'p99_ms', 'client_errors', 'server_errors', 'error_rate_percent',
            )
        }

    @staticmethod
    def _error_dict(item: dict) -> dict:
        return {
            key: item[key]
            for key in ('status', 'method', 'endpoint', 'count', 'last_seen', 'average_latency_ms')
        }
