from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.security import create_access_token, verify_password
from app.schemas.auth import LoginRequest, TokenResponse

router = APIRouter(prefix='/api/auth', tags=['auth'])


@router.post('/token', response_model=TokenResponse)
async def issue_token(
    credentials: LoginRequest,
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    valid_username = credentials.username == settings.username
    valid_password = verify_password(
        credentials.password.get_secret_value(),
        settings.password_hash.get_secret_value(),
    )

    if not (valid_username and valid_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Usuário ou senha inválidos',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    token = create_access_token(settings.username, settings)
    return TokenResponse(access_token=token)
