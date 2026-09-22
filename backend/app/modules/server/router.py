from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.bearer_authentication import require_authenticated_user
from app.modules.server.queries.get_server_overview.get_server_overview_query import (
    GetServerOverviewQuery,
)
from app.modules.server.queries.get_server_overview.get_server_overview_schema import (
    ServerOverviewResponse,
)
from app.modules.server.queries.get_top_processes.get_top_processes_query import (
    GetTopProcessesQuery,
)
from app.modules.server.queries.get_top_processes.get_top_processes_schema import (
    ProcessMetrics,
)

router = APIRouter(prefix='/server', tags=['server'])


@router.get('/overview', response_model=ServerOverviewResponse)
async def get_server_overview(
    query: Annotated[GetServerOverviewQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> ServerOverviewResponse:
    return await query.run()


@router.get('/processes', response_model=list[ProcessMetrics])
async def get_top_processes(
    query: Annotated[GetTopProcessesQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> list[ProcessMetrics]:
    return await query.run()
