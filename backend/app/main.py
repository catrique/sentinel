from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.error_handlers import register_error_handlers
from app.api.router import router
from app.core.config import get_settings, load_apps_config
from app.security.client_ip import ClientIPResolver
from app.security.ip_allowlist import IPAllowlistMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.apps_config = load_apps_config(settings.apps_config)
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    application = FastAPI(
        title='Sentinel API',
        lifespan=lifespan,
        middleware=[
            Middleware(
                IPAllowlistMiddleware,
                allowed_client_ips=settings.allowed_client_ips,
                client_ip_resolver=ClientIPResolver(settings.trusted_proxy_ips),
            ),
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=settings.allowed_hosts,
                www_redirect=False,
            ),
            Middleware(
                CORSMiddleware,
                allow_origins=settings.allowed_origins,
                allow_methods=['GET', 'POST'],
                allow_headers=['Authorization', 'Content-Type'],
                allow_credentials=False,
            ),
        ],
    )
    application.include_router(router)
    register_error_handlers(application)

    return application


app = create_app()
