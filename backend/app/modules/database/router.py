from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.bearer_authentication import require_authenticated_user
from app.modules.database.queries.database_schema import (
    DatabaseOverviewResponse, DatabaseProcessesResponse,
    DatabaseQueryDigestDetailResponse, DatabaseQueryDigestsResponse,
    DatabaseTimeseriesResponse,
)
from app.modules.database.queries.get_database_overview.get_database_overview_query import GetDatabaseOverviewQuery
from app.modules.database.queries.get_database_timeseries.get_database_timeseries_query import GetDatabaseTimeseriesQuery
from app.modules.database.queries.get_database_processes.get_database_processes_query import GetDatabaseProcessesQuery
from app.modules.database.queries.get_database_query_digests.get_database_query_digests_query import GetDatabaseQueryDigestsQuery
from app.modules.database.queries.get_database_query_digest_detail.get_database_query_digest_detail_query import GetDatabaseQueryDigestDetailQuery

router = APIRouter(prefix='/database', tags=['database'])


@router.get('/overview', response_model=DatabaseOverviewResponse)
async def get_database_overview(
    query: Annotated[GetDatabaseOverviewQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseOverviewResponse:
    return await query.run()


@router.get('/timeseries', response_model=DatabaseTimeseriesResponse)
async def get_database_timeseries(
    query: Annotated[GetDatabaseTimeseriesQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseTimeseriesResponse:
    return await query.run()


@router.get('/processes', response_model=DatabaseProcessesResponse)
async def get_database_processes(
    query: Annotated[GetDatabaseProcessesQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseProcessesResponse:
    return await query.run()


@router.get('/query-digests', response_model=DatabaseQueryDigestsResponse)
async def get_database_query_digests(
    query: Annotated[GetDatabaseQueryDigestsQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseQueryDigestsResponse:
    return await query.run()


@router.get('/query-digests/{digest}', response_model=DatabaseQueryDigestDetailResponse)
async def get_database_query_digest_detail(
    query: Annotated[GetDatabaseQueryDigestDetailQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseQueryDigestDetailResponse:
    return await query.run()
