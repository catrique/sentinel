from typing import Annotated, Literal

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
        search: Annotated[str | None, Query(max_length=128)] = None,
        engine: Annotated[str | None, Query(max_length=64)] = None,
        minimum_bytes: Annotated[int | None, Query(ge=0)] = None,
        sort: Literal['schema', 'table', 'engine', 'rows_estimate', 'data_bytes', 'index_bytes', 'total_bytes', 'data_free_bytes'] = 'total_bytes',
        direction: Literal['asc', 'desc'] = 'desc',
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
        limit: Annotated[int | None, Query(ge=1, le=100, deprecated=True)] = None,
    ) -> None:
        self.sampler = sampler
        self.parameters = {
            'schema': schema, 'limit': limit or page_size, 'search': search,
            'engine': engine, 'minimum_bytes': minimum_bytes, 'sort': sort,
            'direction': direction, 'page': page,
        }

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseTablesResponse]:
        response = self.sampler.get_tables(**self.parameters)
        return QueryResult(data=response, total_rows=response.total)
