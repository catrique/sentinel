from typing import Annotated

from anyio import to_thread
from fastapi import Depends

from app.modules.applications.queries.application_schema import ApplicationsResponse
from app.modules.applications.services.application_monitoring import (
    ApplicationMonitoringService,
)
from app.modules.applications.services.dependencies import (
    get_application_monitoring_service,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class ListApplicationsQuery(BaseQuery[ApplicationsResponse]):
    def __init__(
        self,
        service: Annotated[
            ApplicationMonitoringService,
            Depends(get_application_monitoring_service),
        ],
    ) -> None:
        self.service = service

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[ApplicationsResponse]:
        items = await to_thread.run_sync(self.service.list_applications)
        return QueryResult(data=ApplicationsResponse(items=items), total_rows=len(items))
