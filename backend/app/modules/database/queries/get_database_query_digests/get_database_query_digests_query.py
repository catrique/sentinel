from typing import Annotated, Literal

from fastapi import Depends, Query

from app.modules.database.queries.database_schema import DatabaseQueryDigestsResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseQueryDigestsQuery(BaseQuery[DatabaseQueryDigestsResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        search: Annotated[str | None, Query(max_length=200)] = None,
        schema: Annotated[str | None, Query(max_length=128)] = None,
        sort: Literal[
            'executions', 'total_ms', 'average_ms', 'max_ms',
            'rows_examined', 'rows_sent', 'errors', 'last_seen',
        ] = 'total_ms',
        direction: Literal['asc', 'desc'] = 'desc',
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
        errors_only: bool = False,
    ) -> None:
        self.sampler = sampler
        self.parameters = {
            'search': search, 'schema': schema, 'sort': sort,
            'direction': direction, 'page': page, 'page_size': page_size,
            'errors_only': errors_only,
        }

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseQueryDigestsResponse]:
        response = self.sampler.get_query_digests(**self.parameters)
        return QueryResult(data=response, total_rows=response.total)
