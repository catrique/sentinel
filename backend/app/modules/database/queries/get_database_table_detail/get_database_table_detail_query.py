from typing import Annotated

from fastapi import Depends, Path

from app.modules.database.queries.database_schema import DatabaseTableDetailResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult

IDENTIFIER_PATTERN = r'^[A-Za-z0-9_$-]{1,128}$'


class GetDatabaseTableDetailQuery(BaseQuery[DatabaseTableDetailResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        schema: Annotated[str, Path(pattern=IDENTIFIER_PATTERN)],
        table: Annotated[str, Path(pattern=IDENTIFIER_PATTERN)],
    ) -> None:
        self.sampler = sampler
        self.schema = schema
        self.table = table

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseTableDetailResponse]:
        return QueryResult(data=self.sampler.get_table_detail(self.schema, self.table))
