from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DatabaseStatus = Literal['online', 'degraded', 'offline', 'unavailable', 'disabled']
SectionStatus = Literal['available', 'unavailable', 'disabled']


class MysqlCapabilities(BaseModel):
    processlist: bool = False
    statement_digest: bool = False


class MysqlServerMetrics(BaseModel):
    version: str | None = None
    uptime_seconds: int | None = Field(default=None, ge=0)


class MysqlConnectionMetrics(BaseModel):
    current: int | None = Field(default=None, ge=0)
    running: int | None = Field(default=None, ge=0)
    max: int | None = Field(default=None, ge=0)
    usage_percent: float | None = Field(default=None, ge=0)
    aborted: int | None = Field(default=None, ge=0)


class MysqlQueryMetrics(BaseModel):
    per_second: float | None = Field(default=None, ge=0)
    selects_per_second: float | None = Field(default=None, ge=0)
    inserts_per_second: float | None = Field(default=None, ge=0)
    updates_per_second: float | None = Field(default=None, ge=0)
    deletes_per_second: float | None = Field(default=None, ge=0)
    slow_queries_total: int | None = Field(default=None, ge=0)


class MysqlNetworkMetrics(BaseModel):
    received_bytes_per_second: float | None = Field(default=None, ge=0)
    sent_bytes_per_second: float | None = Field(default=None, ge=0)


class MysqlProcessMetrics(BaseModel):
    pid: int = Field(ge=1)
    name: str
    cpu_percent: float | None = Field(default=None, ge=0)
    memory_bytes: int | None = Field(default=None, ge=0)


class DatabaseOverviewResponse(BaseModel):
    status: DatabaseStatus
    message: str
    sampled_at: datetime
    server: MysqlServerMetrics = Field(default_factory=MysqlServerMetrics)
    connections: MysqlConnectionMetrics = Field(default_factory=MysqlConnectionMetrics)
    queries: MysqlQueryMetrics = Field(default_factory=MysqlQueryMetrics)
    network: MysqlNetworkMetrics = Field(default_factory=MysqlNetworkMetrics)
    process: MysqlProcessMetrics | None = None
    capabilities: MysqlCapabilities = Field(default_factory=MysqlCapabilities)


class DatabaseTimeseriesPoint(BaseModel):
    timestamp: datetime
    queries_per_second: float | None = Field(default=None, ge=0)
    connections: int | None = Field(default=None, ge=0)
    running_connections: int | None = Field(default=None, ge=0)
    cpu_percent: float | None = Field(default=None, ge=0)
    memory_bytes: int | None = Field(default=None, ge=0)


class DatabaseTimeseriesResponse(BaseModel):
    status: DatabaseStatus
    message: str
    items: list[DatabaseTimeseriesPoint]


class DatabaseProcessItem(BaseModel):
    id: int = Field(ge=0)
    user: str
    host: str = ''
    database: str | None = None
    command: str
    running_seconds: int | None = Field(default=None, ge=0)
    state: str | None = None
    query_preview: str | None = None
    category: Literal['executing', 'sleep', 'daemon', 'other'] = 'other'


class DatabaseConnectionSummary(BaseModel):
    total: int = 0
    executing: int = 0
    sleep: int = 0
    daemon: int = 0
    other: int = 0
    longest_running_seconds: int | None = None


class DatabaseProcessesResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseProcessItem] = Field(default_factory=list)
    summary: DatabaseConnectionSummary = Field(default_factory=DatabaseConnectionSummary)
    page: int = 1
    page_size: int = 25
    total: int = 0
    total_pages: int = 0


class DatabaseQueryTiming(BaseModel):
    total_ms: float | None = None
    average_ms: float | None = None
    max_ms: float | None = None


class DatabaseQueryRows(BaseModel):
    examined: int | None = None
    sent: int | None = None


class DatabaseQueryDigest(BaseModel):
    schema_name: str | None = Field(default=None, validation_alias='schema', serialization_alias='schema')
    digest: str | None = None
    query: str
    statement_type: str
    tables: list[str] | None = None
    transactional: bool = False
    origin: Literal['sentinel', 'unidentified'] = 'unidentified'
    source_application: str | None = None
    source_identification_method: str = 'not_identified'
    source_confidence: Literal['high', 'medium', 'low', 'none'] = 'none'
    endpoint: str = 'Não identificado'
    high_cost: bool = False
    executions: int = Field(ge=0)
    timing: DatabaseQueryTiming
    rows: DatabaseQueryRows
    errors: int | None = None
    warnings: int | None = None
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    last_execution_at: datetime | None = None


class DatabaseQueryDigestsResponse(BaseModel):
    status: SectionStatus
    message: str
    sampled_at: datetime | None = None
    items: list[DatabaseQueryDigest] = Field(default_factory=list)
    transactional_items: list[DatabaseQueryDigest] = Field(default_factory=list)
    coverage_limited: bool = False
    page: int = 1
    page_size: int = 25
    total: int = 0
    total_pages: int = 0


class DatabaseQueryDigestDetailResponse(BaseModel):
    status: SectionStatus
    message: str
    digest: DatabaseQueryDigest | None = None
