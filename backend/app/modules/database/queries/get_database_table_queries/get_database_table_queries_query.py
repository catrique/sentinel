from typing import Annotated

from fastapi import Depends, Path, Query

from app.modules.database.queries.database_schema import DatabaseQueryDigestsResponse
from app.modules.database.queries.get_database_table_detail.get_database_table_detail_query import IDENTIFIER_PATTERN
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseTableQueriesQuery(BaseQuery[DatabaseQueryDigestsResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        schema: Annotated[str, Path(pattern=IDENTIFIER_PATTERN)],
        table: Annotated[str, Path(pattern=IDENTIFIER_PATTERN)],
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> None:
        self.sampler = sampler
        self.schema = schema
        self.table = table
        self.page = page
        self.page_size = page_size

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseQueryDigestsResponse]:
        response = self.sampler.get_table_queries(
            self.schema, self.table, self.page, self.page_size
        )
        return QueryResult(data=response, total_rows=response.total)
