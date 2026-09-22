from typing import Annotated

from fastapi import Depends, Query

from app.modules.database.queries.database_schema import DatabaseTablesResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseTablesQuery(BaseQuery[DatabaseTablesResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        schema: Annotated[str | None, Query(max_length=128)] = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> None:
        self.sampler = sampler
        self.schema = schema
        self.limit = limit

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseTablesResponse]:
        response = self.sampler.get_tables(self.schema, self.limit)
        return QueryResult(data=response, total_rows=len(response.items))
