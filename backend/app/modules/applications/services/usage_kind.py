"""Conservative presentation category for discovered applications."""

import re

from app.modules.applications.entities.application import ApplicationDefinition


INFRASTRUCTURE_NAMES = {
    'sentinel', 'sentinel-api', 'prometheus', 'grafana', 'loki', 'jaeger',
    'nginx', 'redis', 'mysql', 'mariadb', 'postgres', 'postgresql',
    'node-exporter', 'cadvisor',
}


def usage_kind(application: ApplicationDefinition) -> str:
    name = re.sub(r'[^a-z0-9]+', '-', application.name.casefold()).strip('-')
    if (application.type in {'technical_pattern', 'static_pattern'} or name in INFRASTRUCTURE_NAMES
            or name.startswith('sentinel-') or name.endswith(('-exporter', '-metrics'))):
        return 'infrastructure'
    if re.search(r'(?:^|-)(?:worker|consumer|scheduler|queue|cron)(?:-|$)', name):
        return 'worker'
    if not application.routes and not application.domains:
        return 'unknown'
    if name.endswith(('-api', '-backend')) or any(
        route == '/api' or route.startswith('/api/') for route in application.routes
    ) or any(domain.startswith('api.') for domain in application.domains):
        return 'api'
    return 'web'
