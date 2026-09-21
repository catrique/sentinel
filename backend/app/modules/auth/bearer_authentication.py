from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail='Credenciais inválidas ou expiradas',
        headers={'WWW-Authenticate': 'Bearer'},
    )


async def require_authenticated_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    if credentials is None or credentials.scheme.lower() != 'bearer':
        raise unauthorized()

    try:
        subject = decode_access_token(credentials.credentials, settings)
    except InvalidTokenError:
        raise unauthorized() from None

    if not compare_digest(subject.encode(), settings.username.encode()):
        raise unauthorized()

    return subject
