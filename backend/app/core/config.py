import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_prefix='SENTINEL_',
        extra='ignore',
    )

    node_name: str
    environment: str
    api_host: str = '127.0.0.1'
    api_port: int = Field(default=8000, ge=1, le=65535)
    username: str
    password_hash: SecretStr = Field(min_length=1)
    secret_key: SecretStr = Field(min_length=32)
    token_expire_minutes: int = Field(default=60, gt=0)
    apps_config: Path = Path('apps.yml')


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


def load_apps_config(config_path: Path) -> dict[str, Any]:
    resolved_path = config_path.expanduser()
    if not resolved_path.is_absolute():
        resolved_path = Path.cwd() / resolved_path

    if not resolved_path.is_file():
        logger.warning(
            'Arquivo de aplicações não encontrado em %s; continuando sem aplicações.',
            resolved_path,
        )
        return {'applications': []}

    try:
        with resolved_path.open(encoding='utf-8') as config_file:
            loaded = yaml.safe_load(config_file) or {}
    except (OSError, yaml.YAMLError) as error:
        logger.warning(
            'Não foi possível carregar o arquivo de aplicações %s: %s',
            resolved_path,
            error,
        )
        return {'applications': []}

    if not isinstance(loaded, dict) or not isinstance(
        loaded.get('applications', []), list
    ):
        logger.warning(
            'Formato inválido em %s; continuando sem aplicações.', resolved_path
        )
        return {'applications': []}

    return loaded
