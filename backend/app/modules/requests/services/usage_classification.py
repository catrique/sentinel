"""One definition of application utilization across live and durable rankings."""

import re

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
    # Internal networks can contain real users. Only evidenced technical
    # paths and recognizable crawler signatures are excluded.
    if event.user_agent and re.search(
        r'(?i)(?:googlebot|bingbot|duckduckbot|baiduspider|yandexbot|'
        r'facebookexternalhit|twitterbot|slurp|applebot|semrushbot|ahrefsbot|'
        r'kube-probe|uptimerobot|nagios|zabbix|prometheus|blackbox.exporter)',
        event.user_agent,
    ):
        return False
    return True
