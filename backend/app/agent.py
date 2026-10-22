"""Sentinel Agent: local collectors, outbound authenticated HTTPS snapshots.

Run with ``python -m app.agent`` on a monitored host. No inbound listener.
"""

import asyncio
import json
import logging
import socket
from datetime import datetime, timezone
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from app.core.config import get_settings
from app.main import create_app, lifespan
from app.modules.applications.services.application_monitoring import ApplicationMonitoringService

logger = logging.getLogger(__name__)


def snapshot(state) -> dict:
    service = ApplicationMonitoringService(
        registry=state.application_registry,
        pm2_runtime=state.pm2_runtime,
        process_metrics_sampler=state.application_process_metrics_sampler,
        requests_repository=state.nginx_access_log_repository,
        state_store=state.state_store,
    )
    system = state.system_metrics_sampler.get_snapshot()
    mysql = state.mysql_metrics_sampler.get_overview()
    nginx = state.nginx_access_log_repository.current()
    return {
        'host_id': state.state_store.host_id(),
        'hostname': socket.gethostname(),
        'observed_at': datetime.now(timezone.utc).isoformat(),
        'system': {
            'sampled_at': system.sampled_at.isoformat() if system else None,
            'cpu_percent': system.cpu.percent if system else None,
            'memory_percent': system.memory.percent if system else None,
            'memory_used_bytes': system.memory.used_bytes if system else None,
        },
        'applications': [item.model_dump(mode='json') for item in service.list_applications()],
        'mysql': mysql.model_dump(mode='json'),
        'collectors': {
            'nginx_log': nginx.state,
            'processes': state.pm2_runtime.snapshot().providers,
        },
    }


def destination_url(value: str | None) -> str:
    parsed = urlsplit(value or '')
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username
            or parsed.password or parsed.fragment or parsed.query):
        raise ValueError('SENTINEL_CENTRAL_URL deve ser HTTPS, sem credenciais na URL.')
    return value.rstrip('/') + '/api/agent/snapshots'


def send_snapshot(url: str, token: str, payload: dict) -> None:
    body = json.dumps(payload, separators=(',', ':')).encode('utf-8')
    if len(body) > 2_000_000:
        raise ValueError('Snapshot acima do limite de 2 MB.')
    request = Request(
        url, data=body, method='POST',
        headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {token}'},
    )
    with urlopen(request, timeout=10) as response:
        if response.status != 204:
            raise RuntimeError(f'Central recusou snapshot: HTTP {response.status}')


async def run() -> None:
    settings = get_settings()
    url = destination_url(settings.central_url)
    token = settings.agent_token.get_secret_value()
    if len(token) < 32:
        raise ValueError('SENTINEL_AGENT_TOKEN deve conter ao menos 32 caracteres aleatórios.')
    application = create_app()
    async with lifespan(application):
        while True:
            try:
                await asyncio.to_thread(send_snapshot, url, token, snapshot(application.state))
            except Exception as error:
                logger.warning('Falha no envio ao Sentinel Central: %s', type(error).__name__)
            await asyncio.sleep(settings.agent_push_interval_seconds)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
