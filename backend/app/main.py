from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.error_handlers import register_error_handlers
from app.api.router import router
from app.core.config import PROJECT_ROOT, get_settings, load_apps_config
from app.core.state_store import StateStore
from app.modules.requests.services.reach_sketch import reach_key
from app.modules.applications.services.discovered_application_registry import DiscoveredApplicationRegistry
from app.modules.applications.services.nginx_discovery import NginxDiscovery
from app.modules.applications.services.application_process_metrics_sampler import (
    ApplicationProcessMetricsSampler,
)
from app.modules.applications.services.availability_sampler import AvailabilitySampler
from app.modules.applications.services.runtime.discovered_runtime import optional_runtime
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.services.mysql_client import MysqlClient
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.modules.database.services.mysql_process_monitor import MysqlProcessMonitor
from app.modules.requests.repositories.nginx_access_log_repository import (
    MultiNginxAccessLogRepository, NginxAccessLogRepository,
)
from app.modules.requests.services.nginx_log_sampler import NginxLogSampler
from app.modules.requests.services.ignored_request_paths import IgnoredRequestPaths
from app.modules.server.collectors.system_metrics_collector import (
    SystemMetricsCollector,
)
from app.modules.server.services.system_metrics_sampler import SystemMetricsSampler
from app.modules.server.services.top_processes_sampler import TopProcessesSampler
from app.security.client_ip import ClientIPResolver
from app.security.ip_allowlist import IPAllowlistMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    apps_config = load_apps_config(settings.apps_config)
    state_path = (settings.state_db_path or settings.data_dir / 'state.sqlite3').expanduser()
    if not state_path.is_absolute():
        state_path = PROJECT_ROOT / state_path
    backup_path = settings.state_backup_path.expanduser() if settings.state_backup_path else state_path.with_suffix('.backup.sqlite3')
    if not backup_path.is_absolute():
        backup_path = PROJECT_ROOT / backup_path
    state_store = StateStore(
        state_path,
        retention_days=settings.state_retention_days,
        hourly_retention_days=settings.state_hourly_retention_days,
        reach_key=reach_key(settings.secret_key.get_secret_value()) if settings.reach_client_ip_verified else None,
    )
    app.state.state_store = state_store
    nginx_discovery = NginxDiscovery(settings.nginx_config_dir)
    discovered_logs = nginx_discovery.snapshot().access_logs if settings.nginx_enabled else ()
    log_paths = (settings.nginx_access_log,) if settings.nginx_access_log else discovered_logs
    if not log_paths:
        log_paths = (None,)
    app.state.apps_config = apps_config
    pm2_runtime = optional_runtime(settings.application_process_sample_interval_seconds)
    app.state.pm2_runtime = pm2_runtime
    app.state.nginx_discovery = nginx_discovery
    app.state.application_registry = DiscoveredApplicationRegistry(
        pm2_runtime, nginx_discovery, apps_config,
        cache_seconds=settings.application_process_sample_interval_seconds,
    )
    app.state.application_registry.refresh()
    process_metrics_sampler = ApplicationProcessMetricsSampler(
        pm2_runtime,
        interval_seconds=settings.application_process_sample_interval_seconds,
    )
    app.state.application_process_metrics_sampler = process_metrics_sampler
    availability_sampler = AvailabilitySampler(
        app.state.application_registry, pm2_runtime, state_store,
        settings.application_process_sample_interval_seconds,
        settings.availability_failure_threshold,
    )
    repositories = []
    for log_path in log_paths:
        if log_path is not None:
            log_path = log_path.expanduser()
            if not log_path.is_absolute():
                log_path = PROJECT_ROOT / log_path
        repositories.append(NginxAccessLogRepository(
            enabled=settings.nginx_enabled, log_path=log_path,
            max_events=settings.nginx_max_events,
            application_matcher=app.state.application_registry,
            ignored_paths=IgnoredRequestPaths.from_config(apps_config),
            state_store=state_store,
        ))
    app.state.nginx_access_log_repository = (
        repositories[0] if len(repositories) == 1 else
        MultiNginxAccessLogRepository(repositories, settings.nginx_max_events)
    )
    nginx_sampler = NginxLogSampler(
        app.state.nginx_access_log_repository, settings.nginx_sample_interval_seconds, state_store
    )
    system_collector = SystemMetricsCollector(settings)
    sampler = SystemMetricsSampler(
        system_collector,
        interval_seconds=settings.system_sample_interval_seconds,
        state_store=state_store,
        persistence_interval_seconds=settings.host_persistence_interval_seconds,
        backup_path=backup_path,
        backup_interval_seconds=settings.state_backup_interval_seconds,
    )
    app.state.system_metrics_sampler = sampler
    top_processes_sampler = TopProcessesSampler(
        system_collector, settings.application_process_sample_interval_seconds,
    )
    app.state.top_processes_sampler = top_processes_sampler
    mysql_sampler = MysqlMetricsSampler(
        settings,
        MysqlClient(settings),
        MysqlMetricsCollector(),
        MysqlProcessMonitor(settings.mysql_process_names),
        state_store,
    )
    app.state.mysql_metrics_sampler = mysql_sampler
    sampler.start()
    top_processes_sampler.start()
    process_metrics_sampler.start()
    availability_sampler.start()
    mysql_sampler.start()
    nginx_sampler.start()
    try:
        yield
    finally:
        nginx_sampler.stop()
        availability_sampler.stop()
        top_processes_sampler.stop()
        mysql_sampler.stop()
        process_metrics_sampler.stop()
        sampler.stop()


def create_app() -> FastAPI:
    settings = get_settings()

    application = FastAPI(
        title='Sentinel API',
        lifespan=lifespan,
        middleware=[
            Middleware(
                IPAllowlistMiddleware,
                allowed_client_ips=settings.allowed_client_ips,
                client_ip_resolver=ClientIPResolver(settings.trusted_proxy_ips),
            ),
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=settings.allowed_hosts,
                www_redirect=False,
            ),
            Middleware(
                CORSMiddleware,
                allow_origins=settings.allowed_origins,
                allow_methods=['GET', 'POST'],
                allow_headers=['Authorization', 'Content-Type'],
                allow_credentials=False,
            ),
        ],
    )
    application.include_router(router)
    register_error_handlers(application)

    return application


app = create_app()
