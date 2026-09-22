from datetime import datetime, timedelta, timezone

from app.modules.applications.entities.application import ApplicationDefinition
from app.modules.applications.queries.application_schema import (
    ApplicationDetail,
    ApplicationEndpoint,
    ApplicationError,
    ApplicationErrors,
    ApplicationLatency,
    ApplicationProcess,
    ApplicationSummary,
    ApplicationStatus,
    TrafficStatus,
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
        requests_repository: NginxAccessLogRepository,
    ) -> None:
        self.registry = registry
        self.pm2_runtime = pm2_runtime
        self.requests_repository = requests_repository

    def list_applications(self) -> list[ApplicationSummary]:
        applications = self.registry.list()
        runtime = self._runtime_snapshot(applications)
        requests = self.requests_repository.refresh()
        return [
            self._summary(application, runtime, requests)
            for application in applications
        ]

    def get_application(self, application_id: str) -> ApplicationDetail | None:
        application = self.registry.get(application_id)
        if application is None:
            return None
        runtime = self._runtime_snapshot((application,))
        requests = self.requests_repository.refresh()
        summary = self._summary(application, runtime, requests)
        processes, manager = self._application_processes(application, runtime)
        events = self._events_for(application.id, requests.events)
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
            restart_count=sum(process.restart_count for process in processes),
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
        requests: RepositorySnapshot,
    ) -> ApplicationSummary:
        processes, _manager = self._application_processes(application, runtime)
        runtime_status = self._runtime_status(application, runtime, processes)
        events = self._events_for(application.id, requests.events)
        statistics = RequestStatistics.overview(events)
        latency = statistics['latency']
        status_groups = statistics['status_groups']
        last_access = max((event.timestamp for event in events), default=None)
        return ApplicationSummary(
            id=application.id,
            name=application.name,
            status=runtime_status,
            runtime_status=runtime_status,
            traffic_status=self._traffic_status(requests, last_access),
            cpu_percent=round(sum(process.cpu_percent for process in processes), 2),
            memory_bytes=sum(process.memory_bytes for process in processes),
            requests_today=statistics['requests']['today'],
            requests_last_hour=statistics['requests']['last_hour'],
            average_ms=latency['average_ms'],
            p90_ms=latency['p90_ms'],
            p95_ms=latency['p95_ms'],
            p99_ms=latency['p99_ms'],
            client_errors=status_groups['4xx'],
            server_errors=status_groups['5xx'],
            error_rate_percent=statistics['error_rate_percent'],
            last_access_at=last_access,
            last_restart_at=max(
                (process.last_restart_at for process in processes if process.last_restart_at),
                default=None,
            ),
            last_publication_at=self._last_publication(application),
        )

    def _application_processes(
        self,
        application: ApplicationDefinition,
        runtime: RuntimeSnapshot,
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
            selected.extend(matches or [self._missing_process(name, 'not_found')])
        return tuple(selected), runtime.manager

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
        if requests.state in {'disabled', 'missing', 'inaccessible'}:
            return 'unavailable'
        if last_access and last_access >= datetime.now(timezone.utc) - timedelta(hours=1):
            return 'active'
        return 'idle'

    @staticmethod
    def _events_for(
        application_id: str, events: tuple[RequestEvent, ...]
    ) -> tuple[RequestEvent, ...]:
        return tuple(event for event in events if event.application_id == application_id)

    @staticmethod
    def _missing_process(name: str, status: ProcessStatus) -> ProcessSnapshot:
        return ProcessSnapshot(name, None, status, 0, 0, None, 0, None)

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
            'last_restart_at': process.last_restart_at,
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
