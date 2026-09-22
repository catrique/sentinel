from typing import Annotated

from anyio import to_thread
from fastapi import Depends, Query

from app.modules.server.collectors.system_metrics_collector import (
    SystemMetricsCollector,
)
from app.modules.server.queries.get_top_processes.get_top_processes_schema import (
    ProcessMetrics,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetTopProcessesQuery(BaseQuery[list[ProcessMetrics]]):
    def __init__(
        self,
        collector: Annotated[SystemMetricsCollector, Depends()],
        limit: Annotated[int, Query(ge=1, le=50)] = 10,
    ) -> None:
        self.collector = collector
        self.limit = limit

    def is_valid(self) -> bool:
        return 1 <= self.limit <= 50

    async def execute(self) -> QueryResult[list[ProcessMetrics]]:
        processes = await to_thread.run_sync(
            self.collector.collect_top_processes,
            self.limit,
        )
        return QueryResult(data=processes, total_rows=len(processes))
