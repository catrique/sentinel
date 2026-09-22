from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.requests.queries.common_schema import RequestsResponseBase


class RequestWindowCounts(BaseModel):
    today: int | None = Field(default=None, ge=0)
    last_hour: int | None = Field(default=None, ge=0)
    last_minute: int | None = Field(default=None, ge=0)
    last_second: int | None = Field(default=None, ge=0)


class RequestLatency(BaseModel):
    average_ms: float | None = Field(default=None, ge=0)
    p50_ms: float | None = Field(default=None, ge=0)
    p90_ms: float | None = Field(default=None, ge=0)
    p95_ms: float | None = Field(default=None, ge=0)
    p99_ms: float | None = Field(default=None, ge=0)
    max_ms: float | None = Field(default=None, ge=0)


class TopIp(BaseModel):
    ip: str
    requests: int = Field(ge=0)
    client_errors: int = Field(ge=0, serialization_alias='4xx')
    server_errors: int = Field(ge=0, serialization_alias='5xx')
    last_seen: datetime


class TopApplication(BaseModel):
    application_id: str | None
    application_name: str
    requests: int = Field(ge=0)
    p95_ms: float = Field(ge=0)
    client_errors: int = Field(ge=0, serialization_alias='4xx')
    server_errors: int = Field(ge=0, serialization_alias='5xx')
    error_rate_percent: float = Field(ge=0, le=100)


class RequestsOverviewResponse(RequestsResponseBase):
    requests: RequestWindowCounts
    unique_ips: int | None = Field(default=None, ge=0)
    error_rate_percent: float | None = Field(default=None, ge=0, le=100)
    latency: RequestLatency
    status_groups: dict[str, int]
    status_codes: dict[str, int]
    top_ips: list[TopIp]
    top_applications: list[TopApplication]
