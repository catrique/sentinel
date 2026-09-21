from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.bearer_authentication import require_authenticated_user
from app.modules.status.queries.get_status.get_status_query import GetStatusQuery
from app.modules.status.queries.get_status.get_status_schema import StatusResponse

router = APIRouter(prefix='/status', tags=['status'])


@router.get('', response_model=StatusResponse)
async def get_status(
    query: Annotated[GetStatusQuery, Depends()],
    _username: Annotated[str, Depends(require_authenticated_user)],
) -> StatusResponse:
    return await query.run()
