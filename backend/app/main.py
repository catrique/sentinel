from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api.error_handlers import register_error_handlers
from app.api.router import router
from app.core.config import get_settings, load_apps_config


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.apps_config = load_apps_config(settings.apps_config)
    yield


def create_app() -> FastAPI:
    get_settings()

    application = FastAPI(title='Sentinel API', lifespan=lifespan)
    application.include_router(router)
    register_error_handlers(application)

    return application


app = create_app()
