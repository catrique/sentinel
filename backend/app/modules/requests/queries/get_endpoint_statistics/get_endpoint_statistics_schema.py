from pydantic import BaseModel, Field

from app.modules.requests.queries.common_schema import RequestsResponseBase


class EndpointStatistic(BaseModel):
    application_id: str | None
    application_name: str
    method: str
    endpoint: str
    requests: int = Field(ge=0)
    average_ms: float = Field(ge=0)
    p50_ms: float = Field(ge=0)
    p90_ms: float = Field(ge=0)
    p95_ms: float = Field(ge=0)
    p99_ms: float = Field(ge=0)
    max_ms: float = Field(ge=0)
    client_errors: int = Field(ge=0, serialization_alias='4xx')
    server_errors: int = Field(ge=0, serialization_alias='5xx')
    error_rate_percent: float = Field(ge=0, le=100)


class EndpointStatisticsResponse(RequestsResponseBase):
    items: list[EndpointStatistic]
