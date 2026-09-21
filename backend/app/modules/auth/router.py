from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.queries.authenticate_user.authenticate_user_query import (
    AuthenticateUserQuery,
)
from app.modules.auth.queries.authenticate_user.authenticate_user_schema import (
    TokenResponse,
)

router = APIRouter(prefix='/auth', tags=['auth'])


@router.post('/token', response_model=TokenResponse)
async def authenticate(
    query: Annotated[AuthenticateUserQuery, Depends()],
) -> TokenResponse:
    return await query.run()
