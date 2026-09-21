from fastapi import APIRouter, Depends

from app.core.security import get_current_username

router = APIRouter(prefix='/api', tags=['status'])


@router.get('/status')
async def sentinel_status(
    _username: str = Depends(get_current_username),
) -> dict[str, str]:
    return {'message': 'Positivo e operando'}
