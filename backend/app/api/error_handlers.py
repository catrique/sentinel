from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.shared.cqrs.cqrs_error import CqrsError
from app.shared.cqrs.error_code import ErrorCode

STATUS_BY_ERROR_CODE = {
    ErrorCode.INVALID_REQUEST: status.HTTP_400_BAD_REQUEST,
    ErrorCode.UNAUTHORIZED: status.HTTP_401_UNAUTHORIZED,
    ErrorCode.FORBIDDEN: status.HTTP_403_FORBIDDEN,
    ErrorCode.NOT_FOUND: status.HTTP_404_NOT_FOUND,
    ErrorCode.INTERNAL_ERROR: status.HTTP_500_INTERNAL_SERVER_ERROR,
    ErrorCode.TEMPORARILY_UNAVAILABLE: status.HTTP_503_SERVICE_UNAVAILABLE,
}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(CqrsError)
    async def handle_cqrs_error(
        _request: Request,
        error: CqrsError,
    ) -> JSONResponse:
        status_code = STATUS_BY_ERROR_CODE[error.error_code]
        headers = {'WWW-Authenticate': 'Bearer'} if status_code == 401 else None
        return JSONResponse(
            status_code=status_code,
            content={'detail': error.message},
            headers=headers,
        )
