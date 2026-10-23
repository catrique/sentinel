"""Stable local host and collection diagnostics contracts."""

import socket
import hmac
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings, get_settings
from app.modules.auth.bearer_authentication import require_authenticated_user
from app.modules.applications.services.usage_ranking import rank_usage
from app.modules.requests.services.nginx_log_sampler import source_set_id
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult

router = APIRouter(tags=['monitoring'])


class HostItem(BaseModel):
    id: str
    hostname: str
    mode: str = 'local'
    status: str
    sampled_at: datetime | None = None
    last_seen_at: datetime | None = None


class HostsResponse(BaseModel):
    items: list[HostItem]


class CollectorStatus(BaseModel):
    state: str
    interval_seconds: float | None = None
    sampled_at: datetime | None = None
    detail: str | None = None
    source_states: list[str] = Field(default_factory=list)
    sources: list[dict] = Field(default_factory=list)


class DiagnosticsResponse(BaseModel):
    host_id: str
    collectors: dict[str, CollectorStatus]
    provider_states: dict[str, str]


class MonitoringOverviewResponse(BaseModel):
    host: HostItem
    applications: dict[str, int]
    requests_state: str
    mysql_state: str


class ManagementHistoryResponse(BaseModel):
    requests: list[dict]
    requests_state: str
    requests_coverage: dict
    requests_coverage_by_period: dict[str, dict]
    incidents: list[dict]
    application_ranking: list[dict]
    least_used_applications: list[dict]
    utilization_period_days: int
    utilization_requested_period_days: int
    utilization_coverage: dict
    utilization_ranking: dict
    host_history: dict[str, list[dict]]
    retention_days: int


class AgentSnapshot(BaseModel):
    host_id: str = Field(min_length=1, max_length=128)
    hostname: str = Field(min_length=1, max_length=255)
    observed_at: datetime
    system: dict = Field(default_factory=dict)
    applications: list[dict] = Field(default_factory=list, max_length=2000)
    mysql: dict = Field(default_factory=dict)
    collectors: dict = Field(default_factory=dict)


class GetHostsQuery(BaseQuery[HostsResponse]):
    def __init__(self, request: Request) -> None:
        self.request = request

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[HostsResponse]:
        sampled = self.request.app.state.system_metrics_sampler.get_snapshot()
        fresh = bool(sampled and (datetime.now(timezone.utc) - sampled.sampled_at).total_seconds()
                     <= 3 * get_settings().system_sample_interval_seconds)
        item = HostItem(
            id=self.request.app.state.state_store.host_id(),
            hostname=socket.gethostname(),
            status='online' if fresh else 'unknown',
            sampled_at=sampled.sampled_at if sampled else None,
        )
        items = [item]
        now = datetime.now(timezone.utc)
        for remote in self.request.app.state.state_store.remote_hosts():
            if remote['host_id'] == item.id:
                continue
            received = datetime.fromisoformat(remote['received_at'])
            observed = datetime.fromisoformat(remote['observed_at'])
            items.append(HostItem(
                id=remote['host_id'], hostname=remote['hostname'], mode='agent',
                status='online' if (now - received).total_seconds() <= max(
                    90, 3 * get_settings().agent_push_interval_seconds
                ) else 'offline',
                sampled_at=observed, last_seen_at=received,
            ))
        return QueryResult(data=HostsResponse(items=items), total_rows=len(items))


class GetDiagnosticsQuery(BaseQuery[DiagnosticsResponse]):
    def __init__(self, request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> None:
        self.request = request
        self.settings = settings

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DiagnosticsResponse]:
        state = self.request.app.state
        system = state.system_metrics_sampler.get_snapshot()
        mysql = state.mysql_metrics_sampler.get_overview()
        nginx = state.nginx_access_log_repository.current()
        runtime = state.pm2_runtime.current()
        nginx_config = state.nginx_discovery.current()
        return QueryResult(data=DiagnosticsResponse(
            host_id=state.state_store.host_id(),
            collectors={
                'host': CollectorStatus(
                    state=('available' if system and
                           (datetime.now(timezone.utc) - system.sampled_at).total_seconds()
                           <= 3 * self.settings.system_sample_interval_seconds else 'unavailable'),
                    interval_seconds=self.settings.system_sample_interval_seconds,
                    sampled_at=system.sampled_at if system else None,
                ),
                'processes': CollectorStatus(
                    state=runtime.availability,
                    interval_seconds=self.settings.application_process_sample_interval_seconds,
                ),
                'nginx_config': CollectorStatus(state=nginx_config.state),
                'nginx_log': CollectorStatus(
                    state=('stale' if nginx.last_checked_at and
                           (datetime.now(timezone.utc) - nginx.last_checked_at).total_seconds()
                           > 3 * self.settings.nginx_sample_interval_seconds else nginx.state),
                    interval_seconds=self.settings.nginx_sample_interval_seconds,
                    sampled_at=nginx.last_checked_at,
                    detail='Cobertura parcial' if nginx.truncated else None,
                    source_states=list(nginx.source_states),
                    sources=list(nginx.source_diagnostics),
                ),
                'mysql_summary': CollectorStatus(
                    state=mysql.status,
                    interval_seconds=self.settings.mysql_sample_interval_seconds,
                    sampled_at=mysql.sampled_at,
                ),
                'mysql_ranking': CollectorStatus(
                    state='available' if mysql.capabilities.statement_digest else 'unavailable',
                    interval_seconds=self.settings.mysql_ranking_interval_seconds,
                ),
            },
            provider_states=runtime.providers,
        ), total_rows=1)


class GetMonitoringOverviewQuery(BaseQuery[MonitoringOverviewResponse]):
    def __init__(self, request: Request) -> None:
        self.request = request

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[MonitoringOverviewResponse]:
        state = self.request.app.state
        sampled = state.system_metrics_sampler.get_snapshot()
        fresh = bool(sampled and (datetime.now(timezone.utc) - sampled.sampled_at).total_seconds()
                     <= 3 * get_settings().system_sample_interval_seconds)
        applications = [item for item in state.application_registry.list()
                        if item.type == 'application']
        runtime = state.pm2_runtime.current()
        counts = {'online': 0, 'offline': 0, 'degraded': 0, 'unknown': 0}
        for application in applications:
            if not application.runtime:
                counts['unknown'] += 1
                continue
            provider_state = runtime.providers.get(application.runtime.type, runtime.availability)
            if provider_state == 'unavailable':
                counts['unknown'] += 1
                continue
            processes = [item for item in runtime.processes
                         if item.name in application.runtime.process_names
                         and (application.runtime.type == 'mixed'
                              or item.manager == application.runtime.type)]
            online = sum(item.status == 'online' for item in processes)
            key = ('unknown' if not processes and runtime.availability == 'unavailable'
                   else 'online' if processes and online == len(processes)
                   else 'degraded' if online else 'offline')
            counts[key] += 1
        return QueryResult(data=MonitoringOverviewResponse(
            host=HostItem(
                id=state.state_store.host_id(), hostname=socket.gethostname(),
                status='online' if fresh else 'unknown',
                sampled_at=sampled.sampled_at if sampled else None,
            ),
            applications=counts,
            requests_state=state.nginx_access_log_repository.current().state,
            mysql_state=state.mysql_metrics_sampler.get_overview().status,
        ), total_rows=1)


@router.get('/overview', response_model=MonitoringOverviewResponse)
async def overview(
    query: Annotated[GetMonitoringOverviewQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> MonitoringOverviewResponse:
    return await query.run()


@router.get('/overview/history', response_model=ManagementHistoryResponse)
async def overview_history(
    request: Request,
    _username: Annotated[str, Depends(require_authenticated_user)],
    period_days: Annotated[int, Query(ge=0, le=30)] = 30,
    sort_by: Annotated[Literal['reach', 'requests', 'days'], Query()] = 'reach',
) -> ManagementHistoryResponse:
    if period_days not in (0, 1, 7, 30):
        raise HTTPException(status_code=422, detail='Período permitido: desde o início, 1, 7 ou 30 dias.')
    store = request.app.state.state_store
    discovered = list(request.app.state.application_registry.list())
    from app.modules.applications.services.usage_kind import usage_kind
    applications = {item.id: item.display_name for item in discovered
                    if item.type == 'application' and usage_kind(item) in {'web', 'api'}}
    ranking = [{**item, 'display_name': applications.get(item['application_id'], item['application_id'])}
               for item in store.application_totals(30) if item['application_id'] in applications]
    coverage = store.traffic_coverage_periods(set(applications))
    source_snapshot = request.app.state.nginx_access_log_repository.current()
    source_id = source_set_id(source_snapshot)
    requested_coverage = store.telemetry_observation_coverage(
        None if period_days == 0 else period_days, source_set=source_id)
    effective_period = period_days
    if period_days in (7, 30) and not requested_coverage['sufficient']:
        effective_period = 0
    utilization_coverage = requested_coverage if effective_period == period_days else store.telemetry_observation_coverage(
        None, source_set=source_id)
    source_state = source_snapshot.state
    period_usage = store.usage_by_application(None if effective_period == 0 else effective_period,
                                                                     set(applications),
                                                                     since=datetime.fromisoformat(utilization_coverage['first_observed_at'])
                                                                     if effective_period == 0 and utilization_coverage['first_observed_at'] else None)
    if effective_period == 0 and not utilization_coverage['first_observed_at']:
        period_usage = {}
    utilization = rank_usage(discovered, period_usage,
                             utilization_coverage, source_state in {'available', 'empty'}, sort_by,
                             historically_observed_ids={item['application_id'] for item in store.application_totals(90)},
                             allow_partial=effective_period == 0)
    return ManagementHistoryResponse(
        requests=store.daily_totals(30, set(applications)),
        requests_state=source_state,
        requests_coverage=coverage['30d'],
        requests_coverage_by_period=coverage,
        incidents=store.incidents(30),
        application_ranking=ranking[:10],
        least_used_applications=sorted(ranking, key=lambda item: item['requests'])[:5],
        utilization_period_days=effective_period,
        utilization_requested_period_days=period_days,
        utilization_coverage=utilization_coverage,
        utilization_ranking=utilization,
        host_history={metric: store.metric_history('host', metric, 30)
                      for metric in ('cpu_percent', 'memory_percent', 'disk_percent')},
        retention_days=store.retention_days,
    )


@router.get('/hosts', response_model=HostsResponse)
async def hosts(
    query: Annotated[GetHostsQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> HostsResponse:
    return await query.run()


@router.get('/hosts/{host_id}/snapshot', response_model=AgentSnapshot)
async def host_snapshot(
    host_id: str, request: Request,
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> AgentSnapshot:
    for remote in request.app.state.state_store.remote_hosts():
        if remote['host_id'] == host_id:
            return AgentSnapshot.model_validate(remote['payload'])
    raise HTTPException(status_code=404, detail='Host não encontrado.')


@router.post('/agent/snapshots', status_code=204)
async def ingest_agent_snapshot(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    settings = get_settings()
    supplied = authorization.removeprefix('Bearer ') if authorization else ''
    if not supplied or not settings.agent_tokens:
        raise HTTPException(status_code=401, detail='Credencial de agente inválida.')
    declared_length = request.headers.get('content-length', '')
    if declared_length and (not declared_length.isdigit() or int(declared_length) > 2_000_000):
        raise HTTPException(status_code=413, detail='Snapshot grande demais.')
    parts = []
    size = 0
    async for part in request.stream():
        size += len(part)
        if size > 2_000_000:
            raise HTTPException(status_code=413, detail='Snapshot grande demais.')
        parts.append(part)
    try:
        snapshot = AgentSnapshot.model_validate_json(b''.join(parts))
    except ValidationError:
        raise HTTPException(status_code=422, detail='Snapshot inválido.') from None
    expected = settings.agent_tokens.get(snapshot.host_id)
    if expected is None or not hmac.compare_digest(supplied, expected.get_secret_value()):
        raise HTTPException(status_code=401, detail='Credencial de agente inválida.')
    observed = snapshot.observed_at
    if observed.tzinfo is None or abs((datetime.now(timezone.utc) - observed).total_seconds()) > 300:
        raise HTTPException(status_code=422, detail='Horário do agente inválido.')
    request.app.state.state_store.put_remote_host(
        snapshot.host_id, snapshot.hostname, observed.astimezone(timezone.utc).isoformat(),
        snapshot.model_dump(mode='json')
    )


@router.get('/diagnostics/collectors', response_model=DiagnosticsResponse)
async def diagnostics(
    query: Annotated[GetDiagnosticsQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DiagnosticsResponse:
    return await query.run()
