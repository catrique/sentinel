from typing import Annotated

from anyio import to_thread
from fastapi import Depends, Path

from app.modules.applications.queries.application_schema import ApplicationDetail
from app.modules.applications.services.application_monitoring import (
    ApplicationMonitoringService,
)
from app.modules.applications.services.dependencies import (
    get_application_monitoring_service,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.error_code import ErrorCode
from app.shared.cqrs.query_result import QueryResult


class GetApplicationQuery(BaseQuery[ApplicationDetail]):
    def __init__(
        self,
        service: Annotated[
            ApplicationMonitoringService,
            Depends(get_application_monitoring_service),
        ],
        application_id: Annotated[str, Path(min_length=1, max_length=128)],
    ) -> None:
        self.service = service
        self.application_id = application_id

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[ApplicationDetail]:
        application = await to_thread.run_sync(
            self.service.get_application, self.application_id
        )
        if application is None:
            return QueryResult(
                error_code=ErrorCode.NOT_FOUND,
                error_message='Aplicação não encontrada.',
            )
        return QueryResult(data=application, total_rows=1)
