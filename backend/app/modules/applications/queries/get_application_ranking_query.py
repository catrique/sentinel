from typing import Annotated

from anyio import to_thread
from fastapi import Depends, Query

from app.modules.applications.queries.application_schema import ApplicationRankingResponse
from app.modules.applications.services.application_monitoring import ApplicationMonitoringService
from app.modules.applications.services.dependencies import get_application_monitoring_service
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetApplicationRankingQuery(BaseQuery[ApplicationRankingResponse]):
    def __init__(
        self,
        service: Annotated[ApplicationMonitoringService, Depends(get_application_monitoring_service)],
        limit: Annotated[int, Query(ge=1, le=100)] = 10,
    ) -> None:
        self.service = service
        self.limit = limit

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[ApplicationRankingResponse]:
        applications = await to_thread.run_sync(self.service.list_applications)
        ordered = sorted(
            (item for item in applications
             if item.popularity_requests_last_7_days is not None
             and item.request_telemetry_status == 'active'
             and (any(not route.startswith('/sentinel') for route in item.routes)
                  or (item.requests_last_7_days or 0) > 0)),
            key=lambda item: (item.popularity_requests_last_7_days, item.name),
            reverse=True,
        )
        status = (
            applications[0].request_telemetry_status if applications else
            self.service._request_telemetry_status(self.service.requests_repository.current())
        )
        return QueryResult(data=ApplicationRankingResponse(
            telemetry_status=status,
            most_used=ordered[:self.limit],
            least_used=list(reversed(ordered[-self.limit:])),
        ), total_rows=len(applications))
