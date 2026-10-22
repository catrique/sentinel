from fastapi import Request

from app.modules.applications.services.application_monitoring import (
    ApplicationMonitoringService,
)


def get_application_monitoring_service(
    request: Request,
) -> ApplicationMonitoringService:
    return ApplicationMonitoringService(
        registry=request.app.state.application_registry,
        pm2_runtime=request.app.state.pm2_runtime,
        process_metrics_sampler=request.app.state.application_process_metrics_sampler,
        requests_repository=request.app.state.nginx_access_log_repository,
        state_store=request.app.state.state_store,
    )
