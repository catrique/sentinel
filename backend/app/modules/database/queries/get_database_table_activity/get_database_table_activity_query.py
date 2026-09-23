from typing import Annotated, Literal

from fastapi import Depends, Query

from app.modules.database.queries.database_schema import DatabaseTableActivityResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseTableActivityQuery(BaseQuery[DatabaseTableActivityResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        search: Annotated[str | None, Query(max_length=128)] = None,
        schema: Annotated[str | None, Query(max_length=128)] = None,
        sort: Literal[
            'schema', 'table', 'operations', 'reads', 'writes',
            'inserts', 'updates', 'deletes', 'total_wait_ms',
        ] = 'operations',
        direction: Literal['asc', 'desc'] = 'desc',
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> None:
        self.sampler = sampler
        self.parameters = {
            'search': search, 'schema': schema, 'sort': sort,
            'direction': direction, 'page': page, 'page_size': page_size,
        }

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseTableActivityResponse]:
        response = self.sampler.get_table_activity(**self.parameters)
        return QueryResult(data=response, total_rows=response.total)
