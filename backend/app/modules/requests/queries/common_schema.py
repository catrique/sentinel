from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.requests.repositories.nginx_access_log_repository import (
    RepositorySnapshot,
)


class CollectionAvailability(BaseModel):
    state: Literal['available', 'disabled', 'missing', 'inaccessible', 'empty']
    message: str


class RequestsResponseBase(BaseModel):
    availability: CollectionAvailability
    coverage_start: datetime | None
    coverage_end: datetime | None
    events_loaded: int = Field(ge=0)
    truncated: bool


AVAILABILITY_MESSAGES = {
    'available': 'Coleta de requisições operando.',
    'disabled': 'Coleta de requisições desabilitada.',
    'missing': 'Arquivo de acesso não encontrado.',
    'inaccessible': 'Arquivo de acesso sem permissão de leitura.',
    'empty': 'Nenhuma requisição disponível no log.',
}


def response_metadata(snapshot: RepositorySnapshot) -> dict:
    timestamps = [event.timestamp for event in snapshot.events]
    return {
        'availability': {
            'state': snapshot.state,
            'message': AVAILABILITY_MESSAGES[snapshot.state],
        },
        'coverage_start': min(timestamps) if timestamps else None,
        'coverage_end': max(timestamps) if timestamps else None,
        'events_loaded': len(snapshot.events),
        'truncated': snapshot.truncated,
    }
