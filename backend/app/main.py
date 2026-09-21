from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.status import router as status_router
from app.core.config import get_settings, load_apps_config


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.apps_config = load_apps_config(settings.apps_config)
    yield


def create_app() -> FastAPI:
    get_settings()

    application = FastAPI(title='Sentinel API', lifespan=lifespan)
    application.include_router(auth_router)
    application.include_router(status_router)

    @application.get('/health', tags=['health'])
    async def health() -> dict[str, str]:
        return {'status': 'ok'}

    return application


app = create_app()
