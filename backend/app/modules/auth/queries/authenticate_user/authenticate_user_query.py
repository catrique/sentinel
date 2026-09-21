from secrets import compare_digest
from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.security import create_access_token, verify_password
from app.modules.auth.queries.authenticate_user.authenticate_user_schema import (
    AuthenticateUserRequest,
    TokenResponse,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.error_code import ErrorCode
from app.shared.cqrs.query_result import QueryResult


class AuthenticateUserQuery(BaseQuery[TokenResponse]):
    def __init__(
        self,
        credentials: AuthenticateUserRequest,
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> None:
        self.credentials = credentials
        self.settings = settings

    def is_valid(self) -> bool:
        return bool(
            self.credentials.username
            and self.credentials.password.get_secret_value()
        )

    def execute(self) -> QueryResult[TokenResponse]:
        username_is_valid = compare_digest(
            self.credentials.username.encode(),
            self.settings.username.encode(),
        )
        password_is_valid = verify_password(
            self.credentials.password.get_secret_value(),
            self.settings.password_hash.get_secret_value(),
        )

        if not (username_is_valid and password_is_valid):
            return QueryResult(
                error_code=ErrorCode.UNAUTHORIZED,
                error_message='Usuário ou senha inválidos',
            )

        token = create_access_token(self.settings.username, self.settings)
        return QueryResult(data=TokenResponse(access_token=token), total_rows=1)
