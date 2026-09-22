from typing import Annotated

from fastapi import Depends

from app.modules.server.services.system_metrics_sampler import (
    SystemMetricsSampler,
    get_system_metrics_sampler,
)
from app.modules.server.queries.get_server_overview.get_server_overview_schema import (
    ServerOverviewResponse,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.error_code import ErrorCode
from app.shared.cqrs.query_result import QueryResult


class GetServerOverviewQuery(BaseQuery[ServerOverviewResponse]):
    def __init__(
        self,
        sampler: Annotated[SystemMetricsSampler, Depends(get_system_metrics_sampler)],
    ) -> None:
        self.sampler = sampler

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[ServerOverviewResponse]:
        overview = self.sampler.get_snapshot()
        if overview is None:
            return QueryResult(
                error_code=ErrorCode.TEMPORARILY_UNAVAILABLE,
                error_message='A primeira amostra de métricas ainda está sendo coletada.',
            )
        return QueryResult(data=overview, total_rows=1)
