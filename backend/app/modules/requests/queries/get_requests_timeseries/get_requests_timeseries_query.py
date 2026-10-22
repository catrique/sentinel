from typing import Annotated, Literal

from anyio import to_thread
from fastapi import Depends, Query

from app.modules.requests.queries.common_schema import response_metadata
from app.modules.requests.queries.get_requests_timeseries.get_requests_timeseries_schema import (
    RequestsTimeseriesResponse,
)
from app.modules.requests.repositories.dependencies import get_nginx_access_log_repository
from app.modules.requests.repositories.nginx_access_log_repository import NginxAccessLogRepository
from app.modules.requests.services.request_statistics import RequestStatistics
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult

Period = Literal['15m', '1h', '6h', '24h']
Bucket = Literal['second', 'minute', 'hour']


class GetRequestsTimeseriesQuery(BaseQuery[RequestsTimeseriesResponse]):
    def __init__(
        self,
        repository: Annotated[NginxAccessLogRepository, Depends(get_nginx_access_log_repository)],
        period: Annotated[Period, Query()] = '1h',
        bucket: Annotated[Bucket, Query()] = 'minute',
    ) -> None:
        self.repository = repository
        self.period = period
        self.bucket = bucket

    def is_valid(self) -> bool:
        return RequestStatistics.valid_timeseries_combination(self.period, self.bucket)

    async def execute(self) -> QueryResult[RequestsTimeseriesResponse]:
        response = await to_thread.run_sync(self._execute_sync)
        return QueryResult(data=response, total_rows=len(response.buckets))

    def _execute_sync(self) -> RequestsTimeseriesResponse:
        snapshot = self.repository.current()
        return RequestsTimeseriesResponse(
            **response_metadata(snapshot),
            period=self.period,
            bucket=self.bucket,
            buckets=(
                RequestStatistics.timeseries(snapshot.events, self.period, self.bucket)
                if snapshot.telemetry_active
                else []
            ),
        )
