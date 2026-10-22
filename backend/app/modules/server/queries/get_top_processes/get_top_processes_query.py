from typing import Annotated

from fastapi import Depends, Query

from app.modules.server.services.top_processes_sampler import (
    TopProcessesSampler, get_top_processes_sampler,
)
from app.modules.server.queries.get_top_processes.get_top_processes_schema import (
    ProcessMetrics,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.error_code import ErrorCode
from app.shared.cqrs.query_result import QueryResult


class GetTopProcessesQuery(BaseQuery[list[ProcessMetrics]]):
    def __init__(
        self,
        sampler: Annotated[TopProcessesSampler, Depends(get_top_processes_sampler)],
        limit: Annotated[int, Query(ge=1, le=50)] = 10,
    ) -> None:
        self.sampler = sampler
        self.limit = limit

    def is_valid(self) -> bool:
        return 1 <= self.limit <= 50

    async def execute(self) -> QueryResult[list[ProcessMetrics]]:
        snapshot = self.sampler.current()
        if snapshot is None:
            return QueryResult(error_code=ErrorCode.TEMPORARILY_UNAVAILABLE,
                               error_message='Aguardando primeira amostra de processos.')
        processes = snapshot[:self.limit]
        return QueryResult(data=processes, total_rows=len(processes))
