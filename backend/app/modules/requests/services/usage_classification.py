"""One definition of application utilization across live and durable rankings."""

import ipaddress

from app.modules.requests.entities.request_event import RequestEvent


def is_popularity_request(event: RequestEvent) -> bool:
    if not event.use_for_popularity:
        return False
    path = event.uri.split('?', 1)[0].rstrip('/').lower()
    if path in {'/health', '/api/health', '/status', '/api/status', '/metrics', '/api/metrics'}:
        return False
    if path.startswith(('/sentinel/', '/sentinel-api/')) or path in {'/sentinel', '/sentinel-api'}:
        return False
    if path.endswith(('/health', '/healthz', '/ready', '/readiness', '/liveness')):
        return False
    if event.remote_addr:
        try:
            address = ipaddress.ip_address(event.remote_addr)
        except ValueError:
            return False
        if not address.is_global:
            return False
    return True
