from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ApplicationStatus = Literal[
    'online', 'degraded', 'offline', 'unknown', 'not_monitored', 'unavailable'
]
TrafficStatus = Literal['active', 'idle', 'unavailable']
RequestTelemetryStatus = Literal['active', 'disabled', 'unavailable', 'not_configured']
ProcessStatus = Literal['online', 'offline', 'errored', 'not_found', 'unavailable']
ApplicationType = Literal['application', 'orphan_route', 'static_pattern', 'technical_pattern', 'unknown']
RuntimeState = Literal['online', 'degraded', 'offline', 'not_detected', 'unavailable', 'not_monitored']
OverallState = Literal['online', 'degraded', 'offline', 'partial', 'not_monitored']


class ApplicationReason(BaseModel):
    code: str
    message: str


class MonitoringCoverage(BaseModel):
    state: Literal['full', 'runtime_only', 'http_only', 'partial', 'unavailable', 'not_monitored']
    runtime: bool
    http_telemetry: bool
    latency: bool
    errors: bool
    availability_history: bool


class ApplicationSection(BaseModel):
    available: bool
    reason_code: str | None = None
    reason_message: str | None = None
    data: Any = None


class ApplicationDetailsSections(BaseModel):
    summary: ApplicationSection
    availability: ApplicationSection
    runtime: ApplicationSection
    http_telemetry: ApplicationSection
    latency: ApplicationSection
    endpoints: ApplicationSection
    errors: ApplicationSection
    recent_accesses: ApplicationSection


class ApplicationSummary(BaseModel):
    id: str
    name: str
    display_name: str
    raw_name: str
    type: ApplicationType
    usage_kind: Literal['web', 'api', 'worker', 'infrastructure', 'unknown'] = 'unknown'
    discovery_source: str
    correlation_confidence: float = Field(ge=0, le=1)
    correlation_state: str
    overall_status: OverallState
    host_id: str | None = None
    host: str | None = None
    base_route: str | None = None
    domains: list[str] = Field(default_factory=list)
    routes: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    status: ApplicationStatus
    runtime_status: RuntimeState
    traffic_status: TrafficStatus
    request_telemetry_status: RequestTelemetryStatus
    http_telemetry_status: RequestTelemetryStatus
    monitoring_coverage: MonitoringCoverage
    reasons: list[ApplicationReason] = Field(default_factory=list)
    short_reason: str
    detailed_reason: str
    cpu_percent: float | None = Field(default=None, ge=0)
    memory_bytes: int | None = Field(default=None, ge=0)
    cpu: float | None = Field(default=None, ge=0)
    ram: int | None = Field(default=None, ge=0)
    requests_today: int | None = Field(default=None, ge=0)
    requests_last_hour: int | None = Field(default=None, ge=0)
    requests_last_7_days: int | None = Field(default=None, ge=0)
    requests_7d: int | None = Field(default=None, ge=0)
    requests_30d: int | None = Field(default=None, ge=0)
    requests_last_24_hours: int | None = Field(default=None, ge=0)
    popularity_requests_last_7_days: int | None = Field(default=None, ge=0)
    reach_estimate_7d: int | None = Field(default=None, ge=0)
    active_days_7d: int | None = Field(default=None, ge=0)
    relevant_requests_7d: int | None = Field(default=None, ge=0)
    daily_requests: list[dict] = Field(default_factory=list)
    unique_ips_today: int | None = Field(default=None, ge=0)
    average_ms: float | None = Field(default=None, ge=0)
    p90_ms: float | None = Field(default=None, ge=0)
    p95_ms: float | None = Field(default=None, ge=0)
    p95: float | None = Field(default=None, ge=0)
    p99_ms: float | None = Field(default=None, ge=0)
    client_errors: int | None = Field(default=None, ge=0, serialization_alias='4xx')
    server_errors: int | None = Field(default=None, ge=0, serialization_alias='5xx')
    errors_5xx: int | None = Field(default=None, ge=0)
    error_rate_percent: float | None = Field(default=None, ge=0, le=100)
    restart_count: int = Field(ge=0)
    restarts: int = Field(ge=0)
    last_access_at: datetime | None
    last_access_ip: str | None
    request_coverage_from: datetime | None
    request_coverage_to: datetime | None
    request_events_loaded: int = Field(ge=0)
    request_coverage_truncated: bool
    last_start_at: datetime | None
    last_publication_at: datetime | None


class ApplicationsResponse(BaseModel):
    items: list[ApplicationSummary]


class ApplicationRankingResponse(BaseModel):
    period_days: int = 7
    telemetry_status: RequestTelemetryStatus
    most_used: list[ApplicationSummary]
    least_used: list[ApplicationSummary]
    ranking_basis: Literal['reach', 'requests'] = 'requests'
    coverage_ratio: float = Field(default=0, ge=0, le=1)
    no_use_observed: list[ApplicationSummary] = Field(default_factory=list)
    insufficient_data: list[ApplicationSummary] = Field(default_factory=list)


class ApplicationProcess(BaseModel):
    name: str
    pid: int | None
    status: ProcessStatus
    cpu_percent: float | None = Field(default=None, ge=0)
    memory_bytes: int | None = Field(default=None, ge=0)
    uptime_seconds: int | None = Field(default=None, ge=0)
    restart_count: int = Field(ge=0)
    last_start_at: datetime | None


class ApplicationLatency(BaseModel):
    average_ms: float | None = Field(default=None, ge=0)
    p90_ms: float | None = Field(default=None, ge=0)
    p95_ms: float | None = Field(default=None, ge=0)
    p99_ms: float | None = Field(default=None, ge=0)


class ApplicationErrors(BaseModel):
    client_errors: int | None = Field(default=None, ge=0, serialization_alias='4xx')
    server_errors: int | None = Field(default=None, ge=0, serialization_alias='5xx')
    error_rate_percent: float | None = Field(default=None, ge=0, le=100)


class ApplicationLastAccess(BaseModel):
    timestamp: datetime | None
    client_ip: str | None


class ApplicationHttpCoverage(BaseModel):
    coverage_from: datetime | None
    coverage_to: datetime | None
    events_loaded: int = Field(ge=0)
    partial: bool


class ApplicationHttpTelemetry(BaseModel):
    status: RequestTelemetryStatus
    requests_today: int | None = Field(default=None, ge=0)
    requests_last_hour: int | None = Field(default=None, ge=0)
    unique_ips_today: int | None = Field(default=None, ge=0)
    last_access: ApplicationLastAccess
    latency: ApplicationLatency
    errors: ApplicationErrors
    coverage: ApplicationHttpCoverage


class ApplicationRecentAccess(BaseModel):
    timestamp: datetime
    client_ip: str | None
    method: str
    endpoint: str
    status: int = Field(ge=100, le=599)
    latency_ms: float = Field(ge=0)


class ApplicationEndpoint(BaseModel):
    method: str
    endpoint: str
    requests: int = Field(ge=0)
    average_ms: float = Field(ge=0)
    p90_ms: float = Field(ge=0)
    p95_ms: float = Field(ge=0)
    p99_ms: float = Field(ge=0)
    client_errors: int = Field(ge=0, serialization_alias='4xx')
    server_errors: int = Field(ge=0, serialization_alias='5xx')
    error_rate_percent: float = Field(ge=0, le=100)


class ApplicationError(BaseModel):
    status: int = Field(ge=400, le=599)
    method: str
    endpoint: str
    count: int = Field(ge=0)
    last_seen: datetime
    average_latency_ms: float = Field(ge=0)


class ApplicationDetail(ApplicationSummary):
    utilization_periods: dict[str, dict] = Field(default_factory=dict)
    process_manager: str | None
    processes: list[ApplicationProcess]
    uptime_seconds: int | None = Field(default=None, ge=0)
    latency: ApplicationLatency
    errors: ApplicationErrors
    http: ApplicationHttpTelemetry
    recent_accesses: list[ApplicationRecentAccess]
    endpoints: list[ApplicationEndpoint]
    slowest_endpoints: list[ApplicationEndpoint]
    top_errors: list[ApplicationError]
    availability_events: list[dict] = Field(default_factory=list)
    sections: ApplicationDetailsSections
