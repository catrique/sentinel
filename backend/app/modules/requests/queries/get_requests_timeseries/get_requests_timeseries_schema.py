from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.requests.queries.common_schema import RequestsResponseBase


class RequestTimeseriesBucket(BaseModel):
    timestamp: datetime
    requests: int = Field(ge=0)
    errors: int = Field(ge=0)
    average_latency_ms: float | None = Field(default=None, ge=0)
    p95_latency_ms: float | None = Field(default=None, ge=0)


class RequestsTimeseriesResponse(RequestsResponseBase):
    period: str
    bucket: str
    buckets: list[RequestTimeseriesBucket]
