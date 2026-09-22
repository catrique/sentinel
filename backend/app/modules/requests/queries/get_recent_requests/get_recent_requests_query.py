from typing import Annotated

from anyio import to_thread
from fastapi import Depends, Query

from app.modules.requests.queries.common_schema import response_metadata
from app.modules.requests.queries.get_recent_requests.get_recent_requests_schema import (
    RecentRequestsResponse,
)
from app.modules.requests.repositories.dependencies import get_nginx_access_log_repository
from app.modules.requests.repositories.nginx_access_log_repository import NginxAccessLogRepository
from app.modules.requests.services.request_statistics import RequestStatistics
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetRecentRequestsQuery(BaseQuery[RecentRequestsResponse]):
    def __init__(
        self,
        repository: Annotated[NginxAccessLogRepository, Depends(get_nginx_access_log_repository)],
        application_id: Annotated[str | None, Query(max_length=128)] = None,
        method: Annotated[str | None, Query(pattern=r'^[A-Za-z]+$', max_length=16)] = None,
        status: Annotated[int | None, Query(ge=100, le=599)] = None,
        ip: Annotated[str | None, Query(max_length=64)] = None,
        path: Annotated[str | None, Query(max_length=2_048)] = None,
        limit: Annotated[int, Query(ge=1, le=500)] = 100,
    ) -> None:
        self.repository = repository
        self.application_id = application_id
        self.method = method
        self.status = status
        self.ip = ip
        self.path = path
        self.limit = limit

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[RecentRequestsResponse]:
        response = await to_thread.run_sync(self._execute_sync)
        return QueryResult(data=response, total_rows=len(response.items))

    def _execute_sync(self) -> RecentRequestsResponse:
        snapshot = self.repository.refresh()
        return RecentRequestsResponse(
            **response_metadata(snapshot),
            items=(
                RequestStatistics.recent(
                    snapshot.events,
                    application_id=self.application_id,
                    method=self.method,
                    status=self.status,
                    ip=self.ip,
                    path=self.path,
                    limit=self.limit,
                )
                if snapshot.telemetry_active
                else []
            ),
        )
