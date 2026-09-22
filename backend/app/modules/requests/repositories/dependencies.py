from fastapi import Request

from app.modules.requests.repositories.nginx_access_log_repository import (
    NginxAccessLogRepository,
)


def get_nginx_access_log_repository(
    request: Request,
) -> NginxAccessLogRepository:
    return request.app.state.nginx_access_log_repository
