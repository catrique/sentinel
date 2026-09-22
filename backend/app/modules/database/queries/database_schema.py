from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DatabaseStatus = Literal['online', 'offline', 'unavailable', 'disabled']
SectionStatus = Literal['available', 'unavailable', 'disabled']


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
    size_bytes: int | None = Field(default=None, ge=0)
    tables: int = Field(ge=0)


class DatabaseSchemasResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseSchemaItem]


class DatabaseTableItem(BaseModel):
    schema_name: str = Field(validation_alias='schema', serialization_alias='schema')
    table: str
    engine: str | None
    rows_estimate: int | None = Field(default=None, ge=0)
    data_bytes: int | None = Field(default=None, ge=0)
    index_bytes: int | None = Field(default=None, ge=0)
    total_bytes: int | None = Field(default=None, ge=0)


class DatabaseTablesResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseTableItem]


class DatabaseProcessItem(BaseModel):
    id: int = Field(ge=0)
    user: str
    database: str | None
    command: str
    running_seconds: int | None = Field(default=None, ge=0)
    state: str | None
    query_preview: str | None


class DatabaseProcessesResponse(BaseModel):
    status: SectionStatus
    message: str
    items: list[DatabaseProcessItem]
