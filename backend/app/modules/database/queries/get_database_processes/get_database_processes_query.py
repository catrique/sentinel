from typing import Annotated, Literal

from fastapi import Depends, Query

from app.modules.database.queries.database_schema import DatabaseProcessesResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseProcessesQuery(BaseQuery[DatabaseProcessesResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        search: Annotated[str | None, Query(max_length=128)] = None,
        user: Annotated[str | None, Query(max_length=128)] = None,
        schema: Annotated[str | None, Query(max_length=128)] = None,
        command: Annotated[str | None, Query(max_length=64)] = None,
        state: Annotated[str | None, Query(max_length=128)] = None,
        only_running: bool = False,
        sort: Literal['id', 'user', 'host', 'database', 'command', 'running_seconds', 'state'] = 'running_seconds',
        direction: Literal['asc', 'desc'] = 'desc',
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> None:
        self.sampler = sampler
        self.parameters = {
            'search': search, 'user': user, 'schema': schema, 'command': command,
            'state': state, 'only_running': only_running, 'sort': sort,
            'direction': direction, 'page': page, 'page_size': page_size,
        }

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseProcessesResponse]:
        response = self.sampler.get_processes(**self.parameters)
        return QueryResult(data=response, total_rows=response.total)
