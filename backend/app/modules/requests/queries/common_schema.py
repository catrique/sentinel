from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.requests.repositories.nginx_access_log_repository import (
    RepositorySnapshot,
)


class CollectionAvailability(BaseModel):
    state: Literal[
        'available',
        'disabled',
        'not_configured',
        'missing',
        'inaccessible',
        'empty',
        'partial',
        'pending',
        'storage_error',
        'invalid_format',
    ]
    message: str


class RequestsResponseBase(BaseModel):
    availability: CollectionAvailability
    telemetry_status: Literal['active', 'disabled', 'unavailable', 'not_configured']
    source_exists: bool | None
    source_readable: bool | None
    coverage_start: datetime | None
    coverage_end: datetime | None
    last_ingest_at: datetime | None
    last_checked_at: datetime | None = None
    events_loaded: int = Field(ge=0)
    truncated: bool


AVAILABILITY_MESSAGES = {
    'available': 'Coleta de requisições operando.',
    'disabled': 'Coleta de requisições desabilitada.',
    'not_configured': 'Fonte de telemetria HTTP não configurada.',
    'missing': 'Arquivo de acesso não encontrado.',
    'inaccessible': 'Arquivo de acesso sem permissão de leitura.',
    'empty': 'Nenhuma requisição disponível no log.',
    'partial': 'Alguns logs Nginx indisponíveis; cobertura parcial.',
    'pending': 'Aguardando primeira coleta do log Nginx.',
    'storage_error': 'Falha ao persistir checkpoint e agregados.',
    'invalid_format': 'O log contém linhas sem formato HTTP suportado.',
}


def response_metadata(snapshot: RepositorySnapshot) -> dict:
    telemetry_status = {
        'available': 'active',
        'empty': 'active',
        'partial': 'active',
        'pending': 'unavailable',
        'storage_error': 'unavailable',
        'invalid_format': 'unavailable',
        'disabled': 'disabled',
        'not_configured': 'not_configured',
        'missing': 'unavailable',
        'inaccessible': 'unavailable',
    }[snapshot.state]
    return {
        'availability': {
            'state': snapshot.state,
            'message': AVAILABILITY_MESSAGES[snapshot.state],
        },
        'telemetry_status': telemetry_status,
        'source_exists': snapshot.source_exists,
        'source_readable': snapshot.source_readable,
        'coverage_start': snapshot.coverage_start,
        'coverage_end': snapshot.coverage_end,
        'last_ingest_at': snapshot.last_ingest_at,
        'last_checked_at': snapshot.last_checked_at,
        'events_loaded': len(snapshot.events),
        'truncated': snapshot.truncated,
    }
