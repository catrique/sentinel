from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.requests.queries.common_schema import RequestsResponseBase


class RecentRequest(BaseModel):
    timestamp: datetime
    application_id: str | None
    application: str
    ip: str | None
    method: str
    path: str
    normalized_path: str
    status: int = Field(ge=100, le=599)
    latency_ms: float | None = Field(default=None, ge=0)
    upstream_latency_ms: float | None = Field(default=None, ge=0)
    bytes_sent: int = Field(ge=0)
    user_agent: str | None


class RecentRequestsResponse(RequestsResponseBase):
    items: list[RecentRequest]
