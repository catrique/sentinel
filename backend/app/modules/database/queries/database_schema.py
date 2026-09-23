from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DatabaseStatus = Literal['online', 'offline', 'unavailable', 'disabled']
SectionStatus = Literal['available', 'unavailable', 'disabled']
SortDirection = Literal['asc', 'desc']


class MysqlCapabilities(BaseModel):
    catalog_visibility: bool = False
    processlist: bool = False
    statement_digest: bool = False
    table_io_stats: bool = False
    column_metadata: bool = False
    index_metadata: bool = False


class MysqlServerMetrics(BaseModel):
    version: str | None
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


class MysqlBufferPoolMetrics(BaseModel):
    total_bytes: int | None = Field(default=None, ge=0)
    data_bytes: int | None = Field(default=None, ge=0)
    dirty_bytes: int | None = Field(default=None, ge=0)
    free_bytes: int | None = Field(default=None, ge=0)
    usage_percent: float | None = Field(default=None, ge=0, le=100)


class MysqlProcessMetrics(BaseModel):
    pid: int = Field(ge=1)
    name: str
    cpu_percent: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    memory_bytes: int | None = Field(default=None, ge=0)


class DatabaseOverviewResponse(BaseModel):
    status: DatabaseStatus
    message: str
    sampled_at: datetime
    server: MysqlServerMetrics
    connections: MysqlConnectionMetrics
    queries: MysqlQueryMetrics
    network: MysqlNetworkMetrics
    buffer_pool: MysqlBufferPoolMetrics
    process: MysqlProcessMetrics | None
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


class DatabaseSchemaItem(BaseModel):
    schema_name: str = Field(validation_alias='schema', serialization_alias='schema')
    tables: int = Field(ge=0)
    data_bytes: int | None = Field(default=None, ge=0)
    index_bytes: int | None = Field(default=None, ge=0)
    total_bytes: int | None = Field(default=None, ge=0)
    data_free_bytes: int | None = Field(default=None, ge=0)
    relative_percent: float | None = Field(default=None, ge=0, le=100)
    predominant_engine: str | None = None
    last_updated_at: datetime | None = None
    # Kept during the API transition for older clients.
    size_bytes: int | None = Field(default=None, ge=0, exclude=True)


class DatabaseSchemasResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseSchemaItem]
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    total: int = Field(default=0, ge=0)
    total_pages: int = Field(default=0, ge=0)


class DatabaseTableItem(BaseModel):
    schema_name: str = Field(validation_alias='schema', serialization_alias='schema')
    table: str
    engine: str | None
    rows_estimate: int | None = Field(default=None, ge=0)
    data_bytes: int | None = Field(default=None, ge=0)
    index_bytes: int | None = Field(default=None, ge=0)
    total_bytes: int | None = Field(default=None, ge=0)
    data_free_bytes: int | None = Field(default=None, ge=0)
    auto_increment: int | None = Field(default=None, ge=0)
    create_time: datetime | None = None
    update_time: datetime | None = None


class DatabaseTablesResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseTableItem]
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    total: int = Field(default=0, ge=0)
    total_pages: int = Field(default=0, ge=0)


class DatabaseProcessItem(BaseModel):
    id: int = Field(ge=0)
    user: str
    host: str = ''
    database: str | None
    command: str
    running_seconds: int | None = Field(default=None, ge=0)
    state: str | None
    query_preview: str | None
    category: Literal['executing', 'sleep', 'daemon', 'other'] = 'other'


class DatabaseConnectionSummary(BaseModel):
    total: int = Field(ge=0)
    executing: int = Field(ge=0)
    sleep: int = Field(ge=0)
    daemon: int = Field(ge=0)
    other: int = Field(ge=0)
    longest_running_seconds: int | None = Field(default=None, ge=0)


class DatabaseProcessesResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseProcessItem]
    summary: DatabaseConnectionSummary = Field(
        default_factory=lambda: DatabaseConnectionSummary(
            total=0, executing=0, sleep=0, daemon=0, other=0
        )
    )
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    total: int = Field(default=0, ge=0)
    total_pages: int = Field(default=0, ge=0)


class DatabaseQueryTiming(BaseModel):
    total_ms: float | None = Field(default=None, ge=0)
    average_ms: float | None = Field(default=None, ge=0)
    max_ms: float | None = Field(default=None, ge=0)


class DatabaseQueryRows(BaseModel):
    examined: int | None = Field(default=None, ge=0)
    sent: int | None = Field(default=None, ge=0)


class DatabaseQueryDigest(BaseModel):
    schema_name: str | None = Field(
        default=None, validation_alias='schema', serialization_alias='schema'
    )
    digest: str | None
    query: str
    executions: int = Field(ge=0)
    timing: DatabaseQueryTiming
    rows: DatabaseQueryRows
    errors: int | None = Field(default=None, ge=0)
    warnings: int | None = Field(default=None, ge=0)
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    referenced_tables: list[str] = Field(default_factory=list)
    referenced_columns: list[str] = Field(default_factory=list)


class DatabaseQueryDigestsResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseQueryDigest]
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    total: int = Field(default=0, ge=0)
    total_pages: int = Field(default=0, ge=0)


class DatabaseTableActivityItem(BaseModel):
    schema_name: str = Field(validation_alias='schema', serialization_alias='schema')
    table: str
    operations: int | None = Field(default=None, ge=0)
    reads: int | None = Field(default=None, ge=0)
    writes: int | None = Field(default=None, ge=0)
    fetches: int | None = Field(default=None, ge=0)
    inserts: int | None = Field(default=None, ge=0)
    updates: int | None = Field(default=None, ge=0)
    deletes: int | None = Field(default=None, ge=0)
    total_wait_ms: float | None = Field(default=None, ge=0)


class DatabaseTableActivityResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseTableActivityItem]
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    total: int = Field(default=0, ge=0)
    total_pages: int = Field(default=0, ge=0)


class DatabaseColumnMetadata(BaseModel):
    name: str
    ordinal_position: int = Field(ge=1)
    data_type: str
    column_type: str
    nullable: bool
    default: str | None = None
    primary_key: bool
    auto_increment: bool


class DatabaseIndexColumn(BaseModel):
    name: str
    position: int = Field(ge=1)


class DatabaseIndexMetadata(BaseModel):
    name: str
    index_type: str | None = None
    unique: bool
    columns: list[DatabaseIndexColumn]


class DatabaseQueryTableReference(BaseModel):
    schema_name: str | None = Field(
        default=None, validation_alias='schema', serialization_alias='schema'
    )
    table: str
    alias: str | None = None


class DatabaseQueryAlias(BaseModel):
    alias: str
    schema_name: str | None = Field(
        default=None, validation_alias='schema', serialization_alias='schema'
    )
    table: str


class DatabaseQueryColumnReference(BaseModel):
    name: str
    qualifier: str | None = None
    resolved_table: str | None = None
    expression: str


class DatabaseQueryCondition(BaseModel):
    expression: str
    resolved_expression: str
    columns: list[DatabaseQueryColumnReference]


class DatabaseQueryJoin(BaseModel):
    join_type: str
    table: DatabaseQueryTableReference | None = None
    condition: DatabaseQueryCondition | None = None


class DatabaseQueryStructure(BaseModel):
    status: Literal['available', 'not_applicable', 'unavailable']
    message: str
    statement_type: str | None = None
    schemas: list[str] = Field(default_factory=list)
    tables: list[DatabaseQueryTableReference] = Field(default_factory=list)
    aliases: list[DatabaseQueryAlias] = Field(default_factory=list)
    selected_columns: list[DatabaseQueryColumnReference] = Field(default_factory=list)
    where_conditions: list[DatabaseQueryCondition] = Field(default_factory=list)
    joins: list[DatabaseQueryJoin] = Field(default_factory=list)
    group_by: list[str] = Field(default_factory=list)
    order_by: list[str] = Field(default_factory=list)
    limit: str | None = None
    has_subqueries: bool = False
    ctes: list[str] = Field(default_factory=list)


class DatabaseRelatedIndex(BaseModel):
    column: str
    resolved_table: str | None = None
    index_name: str
    index_columns: list[str]


class DatabaseQueryDigestDetailResponse(BaseModel):
    status: SectionStatus
    message: str
    digest: DatabaseQueryDigest | None = None
    structure: DatabaseQueryStructure | None = None
    related_indexes: list[DatabaseRelatedIndex] = Field(default_factory=list)


class DatabaseTableDetailResponse(BaseModel):
    status: SectionStatus
    message: str
    table: DatabaseTableItem | None = None
    columns: list[DatabaseColumnMetadata] = Field(default_factory=list)
    indexes: list[DatabaseIndexMetadata] = Field(default_factory=list)
    activity: DatabaseTableActivityItem | None = None
    columns_status: SectionStatus
    indexes_status: SectionStatus
