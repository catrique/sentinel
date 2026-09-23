import logging
import re
from functools import lru_cache
from ipaddress import IPv4Network, IPv6Network, ip_network
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit

import yaml
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
IPNetwork = IPv4Network | IPv6Network


def parse_csv(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        value = value.split(',')
    return tuple(item.strip() for item in value if item.strip())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_prefix="SENTINEL_",
        extra="ignore",
        hide_input_in_errors=True,
    )

    node_name: str
    environment: str
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=9000, ge=1, le=65535)
    system_disk_path: Path | None = None
    nginx_enabled: bool = False
    nginx_access_log: Path | None = None
    nginx_max_events: int = Field(default=200_000, ge=1, le=1_000_000)
    application_process_sample_interval_seconds: float = Field(
        default=2,
        ge=0.5,
        le=60,
    )
    mysql_enabled: bool = False
    mysql_host: str = '127.0.0.1'
    mysql_port: int = Field(default=3306, ge=1, le=65535)
    mysql_user: str = 'sentinel_monitor'
    mysql_password: SecretStr = SecretStr('')
    mysql_connect_timeout: int = Field(default=3, ge=1, le=30)
    mysql_sample_interval_seconds: float = Field(default=5, ge=1, le=300)
    mysql_process_names: Annotated[tuple[str, ...], NoDecode] = (
        'mysqld',
        'mariadbd',
    )
    mysql_metadata_view: str | None = None
    mysql_column_metadata_view: str | None = None
    mysql_index_metadata_view: str | None = None
    username: str
    password_hash: SecretStr = Field(min_length=1)
    secret_key: SecretStr = Field(min_length=32)
    token_expire_minutes: int = Field(default=60, gt=0)
    apps_config: Path = Path("apps.yml")
    allowed_client_ips: Annotated[tuple[IPNetwork, ...], NoDecode] = ()
    trusted_proxy_ips: Annotated[tuple[IPNetwork, ...], NoDecode] = ()
    allowed_origins: Annotated[tuple[str, ...], NoDecode] = ()
    allowed_hosts: Annotated[tuple[str, ...], NoDecode] = ()

    @field_validator('system_disk_path', 'nginx_access_log', mode='before')
    @classmethod
    def parse_optional_path(cls, value: Any) -> Path | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return Path(value)

    @field_validator('allowed_client_ips', 'trusted_proxy_ips', mode='before')
    @classmethod
    def parse_ip_networks(cls, value: Any) -> tuple[IPNetwork, ...]:
        if isinstance(value, str):
            value = parse_csv(value)
        # strict=True rejects a mistyped CIDR instead of silently widening access.
        return tuple(ip_network(str(item).strip(), strict=True) for item in value)

    @field_validator('allowed_origins', 'allowed_hosts', 'mysql_process_names', mode='before')
    @classmethod
    def parse_string_lists(cls, value: Any) -> tuple[str, ...]:
        return parse_csv(value)

    @field_validator(
        'mysql_metadata_view',
        'mysql_column_metadata_view',
        'mysql_index_metadata_view',
        mode='before',
    )
    @classmethod
    def validate_mysql_metadata_view(cls, value: Any) -> str | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = str(value).strip()
        if not re.fullmatch(r'[A-Za-z0-9_$]+\.[A-Za-z0-9_$]+', normalized):
            raise ValueError('Use schema.view sem crases, espaços ou caracteres especiais.')
        return normalized

    @field_validator('allowed_origins')
    @classmethod
    def validate_origins(cls, origins: tuple[str, ...]) -> tuple[str, ...]:
        for origin in origins:
            parsed = urlsplit(origin)
            if (
                '*' in origin
                or parsed.scheme not in ('http', 'https')
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError('Use origens HTTP(S) explícitas, sem caminho ou wildcard.')
            # Accessing port also validates malformed/out-of-range ports.
            _ = parsed.port
        return origins

    @field_validator('allowed_hosts')
    @classmethod
    def validate_hosts(cls, hosts: tuple[str, ...]) -> tuple[str, ...]:
        for host in hosts:
            if not host or any(char in host for char in '*:/?#@') or any(
                char.isspace() for char in host
            ):
                raise ValueError('Use hosts explícitos, sem esquema, porta ou wildcard.')
        return hosts


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


def load_apps_config(config_path: Path) -> dict[str, Any]:
    resolved_path = config_path.expanduser()
    if not resolved_path.is_absolute():
        resolved_path = PROJECT_ROOT / resolved_path

    if not resolved_path.is_file():
        logger.warning("Arquivo de aplicações não encontrado em %s; continuando sem aplicações.", resolved_path)
        return {"applications": []}

    try:
        with resolved_path.open(encoding="utf-8") as config_file:
            loaded = yaml.safe_load(config_file) or {}
    except (OSError, yaml.YAMLError) as error:
        logger.warning("Não foi possível carregar o arquivo de aplicações %s: %s", resolved_path, error)
        return {"applications": []}

    if not isinstance(loaded, dict) or not isinstance(loaded.get("applications", []), list):
        logger.warning("Formato inválido em %s; continuando sem aplicações.", resolved_path)
        return {"applications": []}

    return loaded
