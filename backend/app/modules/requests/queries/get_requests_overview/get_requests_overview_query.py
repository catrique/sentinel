from typing import Annotated

from anyio import to_thread
from fastapi import Depends

from app.modules.requests.queries.common_schema import response_metadata
from app.modules.requests.queries.get_requests_overview.get_requests_overview_schema import (
    RequestsOverviewResponse,
)
from app.modules.requests.repositories.dependencies import (
    get_nginx_access_log_repository,
)
from app.modules.requests.repositories.nginx_access_log_repository import (
    NginxAccessLogRepository,
)
from app.modules.requests.services.request_statistics import RequestStatistics
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetRequestsOverviewQuery(BaseQuery[RequestsOverviewResponse]):
    def __init__(
        self,
        repository: Annotated[
            NginxAccessLogRepository,
            Depends(get_nginx_access_log_repository),
        ],
    ) -> None:
        self.repository = repository

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[RequestsOverviewResponse]:
        response = await to_thread.run_sync(self._execute_sync)
        return QueryResult(data=response, total_rows=response.events_loaded)

    def _execute_sync(self) -> RequestsOverviewResponse:
        snapshot = self.repository.current()
        return RequestsOverviewResponse(
            **response_metadata(snapshot),
            **(
                RequestStatistics.overview(snapshot.events)
                if snapshot.telemetry_active
                else RequestStatistics.unavailable_overview()
            ),
        )
