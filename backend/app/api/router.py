from fastapi import APIRouter

from app.modules.applications.router import router as applications_router
from app.modules.database.router import router as database_router
from app.modules.auth.router import router as auth_router
from app.modules.health.router import router as health_router
from app.modules.requests.router import router as requests_router
from app.modules.server.router import router as server_router
from app.modules.status.router import router as status_router
from app.modules.monitoring.router import router as monitoring_router

router = APIRouter()
api_router = APIRouter(prefix='/api')

api_router.include_router(auth_router)
api_router.include_router(applications_router)
api_router.include_router(database_router)
api_router.include_router(status_router)
api_router.include_router(server_router)
api_router.include_router(requests_router)
api_router.include_router(monitoring_router)

router.include_router(health_router)
router.include_router(api_router)
