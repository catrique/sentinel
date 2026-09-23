from typing import Annotated, Literal

from fastapi import Depends, Query

from app.modules.database.queries.database_schema import DatabaseSchemasResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseSchemasQuery(BaseQuery[DatabaseSchemasResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        search: Annotated[str | None, Query(max_length=128)] = None,
        sort: Literal['schema', 'tables', 'data_bytes', 'index_bytes', 'total_bytes', 'data_free_bytes'] = 'total_bytes',
        direction: Literal['asc', 'desc'] = 'desc',
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> None:
        self.sampler = sampler
        self.parameters = (search, sort, direction, page, page_size)

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseSchemasResponse]:
        response = self.sampler.get_schemas(*self.parameters)
        return QueryResult(data=response, total_rows=response.total)
