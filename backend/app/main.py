from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.error_handlers import register_error_handlers
from app.api.router import router
from app.core.config import PROJECT_ROOT, get_settings, load_apps_config
from app.modules.applications.services.application_registry import ApplicationRegistry
from app.modules.applications.services.application_process_metrics_sampler import (
    ApplicationProcessMetricsSampler,
)
from app.modules.applications.services.runtime.pm2_runtime import Pm2Runtime
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.services.mysql_client import MysqlClient
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler
from app.modules.database.services.mysql_process_monitor import MysqlProcessMonitor
from app.modules.requests.repositories.nginx_access_log_repository import (
    NginxAccessLogRepository,
)
from app.modules.requests.services.application_matcher import ApplicationMatcher
from app.modules.requests.services.ignored_request_paths import IgnoredRequestPaths
from app.modules.server.collectors.system_metrics_collector import (
    SystemMetricsCollector,
)
from app.modules.server.services.system_metrics_sampler import SystemMetricsSampler
from app.security.client_ip import ClientIPResolver
from app.security.ip_allowlist import IPAllowlistMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    apps_config = load_apps_config(settings.apps_config)
    log_path = settings.nginx_access_log
    if log_path is not None:
        log_path = log_path.expanduser()
        if not log_path.is_absolute():
            log_path = PROJECT_ROOT / log_path
    app.state.apps_config = apps_config
    app.state.application_registry = ApplicationRegistry.from_config(apps_config)
    pm2_runtime = Pm2Runtime()
    app.state.pm2_runtime = pm2_runtime
    process_metrics_sampler = ApplicationProcessMetricsSampler(
        pm2_runtime,
        interval_seconds=settings.application_process_sample_interval_seconds,
    )
    app.state.application_process_metrics_sampler = process_metrics_sampler
    app.state.nginx_access_log_repository = NginxAccessLogRepository(
        enabled=settings.nginx_enabled,
        log_path=log_path,
        max_events=settings.nginx_max_events,
        application_matcher=ApplicationMatcher.from_config(apps_config),
        ignored_paths=IgnoredRequestPaths.from_config(apps_config),
    )
    sampler = SystemMetricsSampler(SystemMetricsCollector(settings))
    app.state.system_metrics_sampler = sampler
    mysql_sampler = MysqlMetricsSampler(
        settings,
        MysqlClient(settings),
        MysqlMetricsCollector(),
        MysqlProcessMonitor(settings.mysql_process_names),
    )
    app.state.mysql_metrics_sampler = mysql_sampler
    sampler.start()
    process_metrics_sampler.start()
    mysql_sampler.start()
    try:
        yield
    finally:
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
