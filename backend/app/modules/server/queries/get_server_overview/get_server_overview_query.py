from typing import Annotated

from anyio import to_thread
from fastapi import Depends

from app.modules.server.collectors.system_metrics_collector import (
    SystemMetricsCollector,
)
from app.modules.server.queries.get_server_overview.get_server_overview_schema import (
    ServerOverviewResponse,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetServerOverviewQuery(BaseQuery[ServerOverviewResponse]):
    def __init__(
        self,
        collector: Annotated[SystemMetricsCollector, Depends()],
    ) -> None:
        self.collector = collector

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[ServerOverviewResponse]:
        overview = await to_thread.run_sync(self.collector.collect_overview)
        return QueryResult(data=overview, total_rows=1)
