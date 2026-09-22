from typing import Annotated, Literal

from anyio import to_thread
from fastapi import Depends, Query

from app.modules.requests.queries.common_schema import response_metadata
from app.modules.requests.queries.get_request_errors.get_request_errors_schema import (
    RequestErrorsResponse,
)
from app.modules.requests.repositories.dependencies import get_nginx_access_log_repository
from app.modules.requests.repositories.nginx_access_log_repository import NginxAccessLogRepository
from app.modules.requests.services.request_statistics import RequestStatistics
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult

Period = Literal['15m', '1h', '6h', '24h']


class GetRequestErrorsQuery(BaseQuery[RequestErrorsResponse]):
    def __init__(
        self,
        repository: Annotated[NginxAccessLogRepository, Depends(get_nginx_access_log_repository)],
        period: Annotated[Period, Query()] = '24h',
        application_id: Annotated[str | None, Query(max_length=128)] = None,
        limit: Annotated[int, Query(ge=1, le=500)] = 100,
    ) -> None:
        self.repository = repository
        self.period = period
        self.application_id = application_id
        self.limit = limit

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[RequestErrorsResponse]:
        response = await to_thread.run_sync(self._execute_sync)
        return QueryResult(data=response, total_rows=len(response.items))

    def _execute_sync(self) -> RequestErrorsResponse:
        snapshot = self.repository.refresh()
        return RequestErrorsResponse(
            **response_metadata(snapshot),
            items=(
                RequestStatistics.errors(
                    snapshot.events,
                    period=self.period,
                    application_id=self.application_id,
                    limit=self.limit,
                )
                if snapshot.telemetry_active
                else []
            ),
        )
