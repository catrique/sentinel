from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.bearer_authentication import require_authenticated_user
from app.modules.database.queries.database_schema import (
    DatabaseOverviewResponse,
    DatabaseProcessesResponse,
    DatabaseQueryDigestsResponse,
    DatabaseSchemasResponse,
    DatabaseTableActivityResponse,
    DatabaseTablesResponse,
    DatabaseTimeseriesResponse,
)
from app.modules.database.queries.get_database_overview.get_database_overview_query import GetDatabaseOverviewQuery
from app.modules.database.queries.get_database_processes.get_database_processes_query import GetDatabaseProcessesQuery
from app.modules.database.queries.get_database_query_digests.get_database_query_digests_query import GetDatabaseQueryDigestsQuery
from app.modules.database.queries.get_database_schemas.get_database_schemas_query import GetDatabaseSchemasQuery
from app.modules.database.queries.get_database_tables.get_database_tables_query import GetDatabaseTablesQuery
from app.modules.database.queries.get_database_table_activity.get_database_table_activity_query import GetDatabaseTableActivityQuery
from app.modules.database.queries.get_database_timeseries.get_database_timeseries_query import GetDatabaseTimeseriesQuery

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


@router.get('/schemas', response_model=DatabaseSchemasResponse)
async def get_database_schemas(
    query: Annotated[GetDatabaseSchemasQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseSchemasResponse:
    return await query.run()


@router.get('/tables', response_model=DatabaseTablesResponse)
async def get_database_tables(
    query: Annotated[GetDatabaseTablesQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseTablesResponse:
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


@router.get('/table-activity', response_model=DatabaseTableActivityResponse)
async def get_database_table_activity(
    query: Annotated[GetDatabaseTableActivityQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> DatabaseTableActivityResponse:
    return await query.run()
