import json
import os
import secrets
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.modules.applications.services.application_monitoring import (
    ApplicationMonitoringService,
)
from app.modules.applications.services.application_registry import ApplicationRegistry
from app.modules.applications.services.runtime.pm2_runtime import Pm2Runtime
from app.modules.applications.services.runtime.process_runtime import (
    ProcessSnapshot,
    ProcessRuntime,
    RuntimeSnapshot,
)
from app.modules.requests.entities.request_event import RequestEvent
from app.modules.requests.repositories.nginx_access_log_repository import RepositorySnapshot


class FakeRuntime(ProcessRuntime):
    def __init__(self, snapshot: RuntimeSnapshot) -> None:
        self.value = snapshot

    def snapshot(self) -> RuntimeSnapshot:
        return self.value


class FakeRepository:
    def __init__(self, events: tuple[RequestEvent, ...] = ()) -> None:
        self.value = RepositorySnapshot(events, 'available', 0, False)

    def refresh(self) -> RepositorySnapshot:
        return self.value


def event(application_id: str, *, status: int = 200) -> RequestEvent:
    return RequestEvent(
        timestamp=datetime.now(timezone.utc) - timedelta(minutes=1),
        remote_addr='192.0.2.10',
        forwarded_for=None,
        host='example.test',
        method='GET',
        uri='/example/items/1',
        request_uri=None,
        status=status,
        request_length=10,
        body_bytes_sent=20,
        request_time=0.2,
        upstream_connect_time=None,
        upstream_header_time=None,
        upstream_response_time=None,
        upstream_status=None,
        referer=None,
        user_agent=None,
        application_id=application_id,
        application_name=application_id,
        normalized_path='/example/items/:id',
    )


class Pm2RuntimeTests(unittest.TestCase):
    def test_jlist_parser_maps_only_safe_process_fields(self) -> None:
        started_at = int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp() * 1_000)
        snapshot = Pm2Runtime.parse_jlist(
            json.dumps(
                [
                    {
                        'name': 'example-api',
                        'pid': 123,
                        'pm2_env': {
                            'status': 'online',
                            'restart_time': 2,
                            'pm_uptime': started_at,
                            'env': {'SECRET': 'never exposed'},
                        },
                        'monit': {'cpu': 1.5, 'memory': 256_000_000},
                    }
                ]
            )
        )
        process = snapshot.processes[0]
        self.assertEqual(snapshot.availability, 'available')
        self.assertEqual((process.name, process.pid, process.status), ('example-api', 123, 'online'))
        self.assertEqual(process.restart_count, 2)
        self.assertNotIn('SECRET', repr(process))


class ApplicationMonitoringServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = ApplicationRegistry.from_config(
            {
                'applications': [
                    {
                        'id': 'example',
                        'name': 'Example',
                        'runtime': {
                            'type': 'pm2',
                            'process_names': ['example-api', 'example-worker'],
                        },
                    }
                ]
            }
        )

    def service(self, processes=(), events=()) -> ApplicationMonitoringService:
        return ApplicationMonitoringService(
            self.registry,
            FakeRuntime(RuntimeSnapshot('pm2', 'available', tuple(processes))),
            FakeRepository(tuple(events)),  # type: ignore[arg-type]
        )

    def test_multiple_processes_are_aggregated_and_partial_runtime_is_degraded(self) -> None:
        now = datetime.now(timezone.utc)
        processes = (
            ProcessSnapshot('example-api', 10, 'online', 1.5, 100, 60, 2, now),
            ProcessSnapshot('example-worker', 11, 'offline', 0.5, 50, None, 3, now),
        )
        item = self.service(processes).list_applications()[0]
        self.assertEqual(item.runtime_status, 'degraded')
        self.assertEqual(item.cpu_percent, 2)
        self.assertEqual(item.memory_bytes, 150)

    def test_missing_process_is_controlled_and_requests_are_correlated_by_id(self) -> None:
        detail = self.service(
            processes=(ProcessSnapshot('example-api', 10, 'online', 1, 100, 60, 0, None),),
            events=(event('example'), event('other', status=500)),
        ).get_application('example')
        assert detail is not None
        self.assertEqual(detail.status, 'degraded')
        self.assertEqual(detail.processes[1].status, 'not_found')
        self.assertEqual(detail.requests_today, 1)
        self.assertEqual(detail.server_errors, 0)


class ApplicationsEndpointsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.password = secrets.token_urlsafe(24)
        cls.password_hash = hash_password(cls.password)
        cls.secret_key = secrets.token_urlsafe(48)
        from app.main import create_app

        cls.create_app = staticmethod(create_app)

    def setUp(self) -> None:
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        apps_path = root / 'apps.yml'
        apps_path.write_text(
            'applications:\n'
            '  - id: example\n'
            '    name: Example\n'
            '    enabled: true\n',
            encoding='utf-8',
        )
        environment = {
            'SENTINEL_NODE_NAME': 'test-node',
            'SENTINEL_ENVIRONMENT': 'test',
            'SENTINEL_USERNAME': 'test-user',
            'SENTINEL_PASSWORD_HASH': self.password_hash,
            'SENTINEL_SECRET_KEY': self.secret_key,
            'SENTINEL_ALLOWED_CLIENT_IPS': '10.1.13.19',
            'SENTINEL_TRUSTED_PROXY_IPS': '127.0.0.1,::1',
            'SENTINEL_ALLOWED_ORIGINS': 'http://localhost:5173',
            'SENTINEL_ALLOWED_HOSTS': 'localhost,127.0.0.1',
            'SENTINEL_APPS_CONFIG': str(apps_path),
            'SENTINEL_NGINX_ENABLED': 'false',
        }
        self.enterContext(patch.dict(os.environ, environment, clear=True))
        settings = Settings(_env_file=None)
        self.enterContext(patch('app.main.get_settings', return_value=settings))
        application = self.create_app()
        application.dependency_overrides[get_settings] = lambda: settings
        self.client = self.enterContext(
            TestClient(application, base_url='http://localhost', client=('10.1.13.19', 12345))
        )
        login = self.client.post(
            '/api/auth/token', json={'username': 'test-user', 'password': self.password}
        )
        self.headers = {'Authorization': f"Bearer {login.json()['access_token']}"}

    def test_endpoints_require_authentication_and_missing_application_returns_404(self) -> None:
        self.assertEqual(self.client.get('/api/applications').status_code, 401)
        response = self.client.get('/api/applications', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['items'][0]['status'], 'not_monitored')
        detail = self.client.get('/api/applications/example', headers=self.headers)
        self.assertEqual(detail.status_code, 200)
        self.assertIn('slowest_endpoints', detail.json())
        self.assertIn('4xx', detail.json())
        missing = self.client.get('/api/applications/missing', headers=self.headers)
        self.assertEqual(missing.status_code, 404)


if __name__ == '__main__':
    unittest.main()
