from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.health.queries.get_health.get_health_query import GetHealthQuery
from app.modules.health.queries.get_health.get_health_schema import HealthResponse

router = APIRouter(prefix='/health', tags=['health'])


@router.get('', response_model=HealthResponse)
async def get_health(
    query: Annotated[GetHealthQuery, Depends()],
) -> HealthResponse:
    return await query.run()
