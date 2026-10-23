import logging
import os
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
_user_data_dir = (
    Path(os.environ.get('LOCALAPPDATA', str(Path.home() / 'AppData' / 'Local'))) / 'Sentinel'
    if os.name == 'nt' else Path.home() / '.local' / 'share' / 'sentinel'
)
DEFAULT_DATA_DIR = _user_data_dir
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
    nginx_enabled: bool = True
    nginx_access_log: Path | None = None
    nginx_config_dir: Path = Path('/etc/nginx')
    nginx_max_events: int = Field(default=200_000, ge=1, le=1_000_000)
    nginx_sample_interval_seconds: float = Field(default=15, ge=1, le=300)
    reach_client_ip_verified: bool = False
    data_dir: Path = DEFAULT_DATA_DIR
    state_db_path: Path | None = None
    state_backup_path: Path | None = None
    state_backup_interval_seconds: int = Field(default=86400, ge=60, le=2_592_000)
    state_retention_days: int = Field(default=365, ge=30, le=3650)
    state_hourly_retention_days: int = Field(default=90, ge=1, le=3650)
    host_persistence_interval_seconds: float = Field(default=60, ge=10, le=3600)
    central_url: str | None = None
    agent_token: SecretStr = SecretStr('')
    agent_tokens: dict[str, SecretStr] = Field(default_factory=dict)
    agent_push_interval_seconds: float = Field(default=30, ge=5, le=3600)
    system_sample_interval_seconds: float = Field(default=5, ge=1, le=300)
    application_process_sample_interval_seconds: float = Field(
        default=15,
        ge=1,
        le=300,
    )
    availability_failure_threshold: int = Field(default=2, ge=1, le=10)
    mysql_enabled: bool = False
    mysql_host: str = '127.0.0.1'
    mysql_port: int = Field(default=3306, ge=1, le=65535)
    mysql_user: str = 'sentinel_monitor'
    mysql_password: SecretStr = SecretStr('')
    mysql_connect_timeout: int = Field(default=3, ge=1, le=30)
    mysql_sample_interval_seconds: float = Field(default=60, ge=1, le=3600)
    mysql_ranking_interval_seconds: float = Field(default=300, ge=1, le=86400)
    mysql_cost_threshold_ms: float = Field(default=500, gt=0)
    mysql_process_names: Annotated[tuple[str, ...], NoDecode] = (
        'mysqld',
        'mariadbd',
    )
    username: str
    password_hash: SecretStr = Field(min_length=1)
    secret_key: SecretStr = Field(min_length=32)
    token_expire_minutes: int = Field(default=60, gt=0)
    apps_config: Path = Path("apps.yml")
    allowed_client_ips: Annotated[tuple[IPNetwork, ...], NoDecode] = ()
    trusted_proxy_ips: Annotated[tuple[IPNetwork, ...], NoDecode] = ()
    allowed_origins: Annotated[tuple[str, ...], NoDecode] = ()
    allowed_hosts: Annotated[tuple[str, ...], NoDecode] = ()

    @field_validator('system_disk_path', 'nginx_access_log', 'state_backup_path', mode='before')
    @classmethod
    def parse_optional_path(cls, value: Any) -> Path | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return Path(value)

    @field_validator('agent_tokens')
    @classmethod
    def validate_agent_tokens(cls, value: dict[str, SecretStr]) -> dict[str, SecretStr]:
        secrets = [token.get_secret_value() for token in value.values()]
        if any(not host_id or len(secret) < 32 for host_id, secret in
               ((host_id, token.get_secret_value()) for host_id, token in value.items())):
            raise ValueError('Cada agente deve ter host_id e credencial de ao menos 32 caracteres.')
        if len(secrets) != len(set(secrets)):
            raise ValueError('Cada agente deve ter uma credencial exclusiva.')
        return value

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
        logger.info("Associações manuais ausentes em %s; descoberta automática ativa.", resolved_path)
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
