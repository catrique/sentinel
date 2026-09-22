from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.bearer_authentication import require_authenticated_user
from app.modules.requests.queries.get_endpoint_statistics.get_endpoint_statistics_query import (
    GetEndpointStatisticsQuery,
)
from app.modules.requests.queries.get_endpoint_statistics.get_endpoint_statistics_schema import (
    EndpointStatisticsResponse,
)
from app.modules.requests.queries.get_recent_requests.get_recent_requests_query import (
    GetRecentRequestsQuery,
)
from app.modules.requests.queries.get_recent_requests.get_recent_requests_schema import (
    RecentRequestsResponse,
)
from app.modules.requests.queries.get_request_errors.get_request_errors_query import (
    GetRequestErrorsQuery,
)
from app.modules.requests.queries.get_request_errors.get_request_errors_schema import (
    RequestErrorsResponse,
)
from app.modules.requests.queries.get_requests_overview.get_requests_overview_query import (
    GetRequestsOverviewQuery,
)
from app.modules.requests.queries.get_requests_overview.get_requests_overview_schema import (
    RequestsOverviewResponse,
)
from app.modules.requests.queries.get_requests_timeseries.get_requests_timeseries_query import (
    GetRequestsTimeseriesQuery,
)
from app.modules.requests.queries.get_requests_timeseries.get_requests_timeseries_schema import (
    RequestsTimeseriesResponse,
)

router = APIRouter(prefix='/requests', tags=['requests'])


@router.get('/overview', response_model=RequestsOverviewResponse)
async def get_requests_overview(
    query: Annotated[GetRequestsOverviewQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> RequestsOverviewResponse:
    return await query.run()


@router.get('/timeseries', response_model=RequestsTimeseriesResponse)
async def get_requests_timeseries(
    query: Annotated[GetRequestsTimeseriesQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> RequestsTimeseriesResponse:
    return await query.run()


@router.get('/recent', response_model=RecentRequestsResponse)
async def get_recent_requests(
    query: Annotated[GetRecentRequestsQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> RecentRequestsResponse:
    return await query.run()


@router.get('/endpoints', response_model=EndpointStatisticsResponse)
async def get_endpoint_statistics(
    query: Annotated[GetEndpointStatisticsQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> EndpointStatisticsResponse:
    return await query.run()


@router.get('/errors', response_model=RequestErrorsResponse)
async def get_request_errors(
    query: Annotated[GetRequestErrorsQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> RequestErrorsResponse:
    return await query.run()
