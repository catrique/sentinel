from typing import Annotated

from fastapi import Depends

from app.modules.database.queries.database_schema import DatabaseTimeseriesResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseTimeseriesQuery(BaseQuery[DatabaseTimeseriesResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
    ) -> None:
        self.sampler = sampler

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseTimeseriesResponse]:
        response = self.sampler.get_timeseries()
        return QueryResult(data=response, total_rows=len(response.items))
