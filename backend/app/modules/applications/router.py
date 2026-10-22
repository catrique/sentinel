from typing import Annotated

from fastapi import APIRouter, Depends, Request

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


@router.get('/discovery')
async def discovery_diagnostics(
    request: Request,
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> dict:
    """Technical Nginx patterns stay in diagnostics, never application list."""
    snapshot = request.app.state.nginx_discovery.snapshot()
    items = [
        {
            'type': route.classification,
            'raw_name': route.path,
            'domain': route.domain,
            'target': route.target,
            'source': 'nginx',
            'match_mode': route.match_mode,
        }
        for route in snapshot.routes if route.classification != 'application'
    ]
    return {'status': snapshot.state, 'items': items, 'count': len(items)}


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
