from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.applications.queries.application_schema import (
    ApplicationDetail,
    ApplicationsResponse,
    ApplicationRankingResponse,
)
from app.modules.applications.queries.get_application_ranking_query import GetApplicationRankingQuery
from app.modules.applications.queries.get_application.get_application_query import (
    GetApplicationQuery,
)
from app.modules.applications.queries.list_applications.list_applications_query import (
    ListApplicationsQuery,
)
from app.modules.auth.bearer_authentication import require_authenticated_user

router = APIRouter(prefix='/applications', tags=['applications'])


@router.get('', response_model=ApplicationsResponse)
async def list_applications(
    query: Annotated[ListApplicationsQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> ApplicationsResponse:
    return await query.run()


@router.get('/ranking', response_model=ApplicationRankingResponse)
async def get_application_ranking(
    query: Annotated[GetApplicationRankingQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> ApplicationRankingResponse:
    return await query.run()


@router.get('/{application_id}', response_model=ApplicationDetail)
async def get_application(
    query: Annotated[GetApplicationQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> ApplicationDetail:
    return await query.run()
