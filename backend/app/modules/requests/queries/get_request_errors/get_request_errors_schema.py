from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.requests.queries.common_schema import RequestsResponseBase


class RequestErrorStatistic(BaseModel):
    application_id: str | None
    application_name: str
    method: str
    endpoint: str
    status: int = Field(ge=400, le=599)
    count: int = Field(ge=0)
    last_seen: datetime
    average_latency_ms: float = Field(ge=0)


class RequestErrorsResponse(RequestsResponseBase):
    items: list[RequestErrorStatistic]
