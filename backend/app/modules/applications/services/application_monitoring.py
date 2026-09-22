from dataclasses import replace
from datetime import datetime, timedelta, timezone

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


class ApplicationMonitoringService:
    def __init__(
        self,
        registry: ApplicationRegistry,
        pm2_runtime: ProcessRuntime,
        process_metrics_sampler: ApplicationProcessMetricsSampler,
        requests_repository: NginxAccessLogRepository,
    ) -> None:
        self.registry = registry
        self.pm2_runtime = pm2_runtime
        self.process_metrics_sampler = process_metrics_sampler
        self.requests_repository = requests_repository

    def list_applications(self) -> list[ApplicationSummary]:
        applications = self.registry.list()
        runtime = self._runtime_snapshot(applications)
        process_metrics = self.process_metrics_sampler.snapshot()
        requests = self.requests_repository.refresh()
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
        requests = self.requests_repository.refresh()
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
            limit=20,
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
        return ApplicationDetail(
            **summary.model_dump(),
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
        last_access = statistics['last_access_at']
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
        return ApplicationSummary(
            id=application.id,
            name=application.name,
            status=runtime_status,
            runtime_status=runtime_status,
            traffic_status=self._traffic_status(requests, last_access),
            request_telemetry_status=telemetry_status,
            cpu_percent=round(sum(cpu_values), 2) if cpu_values else None,
            memory_bytes=sum(memory_values) if memory_values else None,
            requests_today=statistics['requests_today'],
            requests_last_hour=statistics['requests_last_hour'],
            unique_ips_today=statistics['unique_ips_today'],
            average_ms=latency['average_ms'],
            p90_ms=latency['p90_ms'],
            p95_ms=latency['p95_ms'],
            p99_ms=latency['p99_ms'],
            client_errors=statistics['status_4xx'],
            server_errors=statistics['status_5xx'],
            error_rate_percent=statistics['error_rate_percent'],
            restart_count=sum(process.restart_count for process in processes),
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
        if definition.type != 'pm2' or runtime.availability == 'unavailable':
            return (
                tuple(self._missing_process(name, 'unavailable') for name in definition.process_names),
                definition.type,
            )
        selected: list[ProcessSnapshot] = []
        for name in definition.process_names:
            matches = [process for process in runtime.processes if process.name == name]
            selected.extend(
                self._with_process_metrics(process, process_metrics)
                for process in matches
            )
            if not matches:
                selected.append(self._missing_process(name, 'not_found'))
        return tuple(selected), runtime.manager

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
            return 'not_monitored'
        if application.runtime.type != 'pm2' or runtime.availability == 'unavailable':
            return 'unavailable'
        online = sum(process.status == 'online' for process in processes)
        if online == len(processes) and processes:
            return 'online'
        if online:
            return 'degraded'
        return 'offline'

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
            'disabled': 'disabled',
            'not_configured': 'not_configured',
            'missing': 'unavailable',
            'inaccessible': 'unavailable',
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
            application.runtime is not None and application.runtime.type == 'pm2'
            for application in applications
        ):
            return self.pm2_runtime.snapshot()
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
