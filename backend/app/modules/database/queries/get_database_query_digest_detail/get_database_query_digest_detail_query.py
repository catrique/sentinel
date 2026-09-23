from typing import Annotated

from fastapi import Depends, Path

from app.modules.database.queries.database_schema import DatabaseQueryDigestDetailResponse
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetDatabaseQueryDigestDetailQuery(BaseQuery[DatabaseQueryDigestDetailResponse]):
    def __init__(
        self,
        sampler: Annotated[MysqlMetricsSampler, Depends(get_mysql_metrics_sampler)],
        digest: Annotated[str, Path(pattern=r'^[A-Fa-f0-9]{16,128}$')],
    ) -> None:
        self.sampler = sampler
        self.digest = digest

    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[DatabaseQueryDigestDetailResponse]:
        return QueryResult(data=self.sampler.get_query_digest_detail(self.digest))
