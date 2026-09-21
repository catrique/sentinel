from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import ExpiredSignatureError, InvalidTokenError

from app.core.config import Settings, get_settings

ALGORITHM = 'HS256'
password_hasher = PasswordHasher()
bearer_scheme = HTTPBearer(auto_error=False)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(subject: str, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        'sub': subject,
        'iat': now,
        'exp': now + timedelta(minutes=settings.token_expire_minutes),
    }
    return jwt.encode(
        payload,
        settings.secret_key.get_secret_value(),
        algorithm=ALGORITHM,
    )


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail='Credenciais inválidas ou expiradas',
        headers={'WWW-Authenticate': 'Bearer'},
    )


async def get_current_username(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> str:
    if credentials is None or credentials.scheme.lower() != 'bearer':
        raise unauthorized()

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            options={'require': ['sub', 'exp']},
        )
        subject = payload.get('sub')
    except (ExpiredSignatureError, InvalidTokenError):
        raise unauthorized() from None

    if not isinstance(subject, str) or subject != settings.username:
        raise unauthorized()

    return subject
