import os
import secrets
import unittest
from pathlib import Path
from unittest.mock import patch

import psutil
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import hash_password


class ServerMetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.password = secrets.token_urlsafe(24)
        cls.password_hash = hash_password(cls.password)
        cls.secret_key = secrets.token_urlsafe(48)
        with patch.dict(os.environ, cls.build_environment(), clear=True):
            get_settings.cache_clear()
            from app.main import create_app

            cls.create_app = staticmethod(create_app)
            get_settings.cache_clear()

    @classmethod
    def build_environment(cls) -> dict[str, str]:
        return {
            'SENTINEL_NODE_NAME': 'test-node',
            'SENTINEL_ENVIRONMENT': 'test',
            'SENTINEL_USERNAME': 'test-user',
            'SENTINEL_PASSWORD_HASH': cls.password_hash,
            'SENTINEL_SECRET_KEY': cls.secret_key,
            'SENTINEL_ALLOWED_CLIENT_IPS': '10.1.13.19',
            'SENTINEL_TRUSTED_PROXY_IPS': '127.0.0.1,::1',
            'SENTINEL_ALLOWED_ORIGINS': 'http://localhost:5173',
            'SENTINEL_ALLOWED_HOSTS': 'localhost,127.0.0.1',
            'SENTINEL_APPS_CONFIG': str(
                Path(__file__).parents[1] / 'apps.example.yml'
            ),
        }

    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, self.build_environment(), clear=True))
        settings = Settings(_env_file=None)
        self.addCleanup(get_settings.cache_clear)
        self.enterContext(patch('app.main.get_settings', return_value=settings))
        application = self.create_app()
        application.dependency_overrides[get_settings] = lambda: settings
        self.client = self.enterContext(
            TestClient(
                application,
                base_url='http://localhost',
                client=('10.1.13.19', 12345),
            )
        )

    def authorization_headers(self) -> dict[str, str]:
        response = self.client.post(
            '/api/auth/token',
            json={'username': 'test-user', 'password': self.password},
        )
        self.assertEqual(response.status_code, 200)
        return {'Authorization': f"Bearer {response.json()['access_token']}"}

    def overview(self) -> dict:
        response = self.client.get(
            '/api/server/overview',
            headers=self.authorization_headers(),
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_overview_requires_authentication(self) -> None:
        self.assertEqual(self.client.get('/api/server/overview').status_code, 401)

    def test_overview_has_expected_structure(self) -> None:
        body = self.overview()
        self.assertEqual(
            set(body),
            {
                'timestamp',
                'hostname',
                'platform',
                'platform_release',
                'architecture',
                'uptime_seconds',
                'boot_time',
                'cpu',
                'memory',
                'swap',
                'disk',
                'load',
                'network',
            },
        )
        self.assertEqual(
            set(body['network']),
            {'bytes_sent', 'bytes_received', 'packets_sent', 'packets_received'},
        )

    def test_cpu_percent_is_valid(self) -> None:
        percent = self.overview()['cpu']['percent']
        self.assertGreaterEqual(percent, 0)
        self.assertLessEqual(percent, 100)

    def test_memory_values_are_coherent(self) -> None:
        memory = self.overview()['memory']
        self.assertGreater(memory['total_bytes'], 0)
        self.assertLessEqual(memory['used_bytes'], memory['total_bytes'])
        self.assertLessEqual(memory['available_bytes'], memory['total_bytes'])
        self.assertGreaterEqual(memory['percent'], 0)
        self.assertLessEqual(memory['percent'], 100)

    def test_uptime_is_positive(self) -> None:
        self.assertGreater(self.overview()['uptime_seconds'], 0)

    def test_disk_is_collected_on_current_platform(self) -> None:
        disk = self.overview()['disk']
        self.assertTrue(disk['path'])
        self.assertGreater(disk['total_bytes'], 0)
        self.assertLessEqual(disk['used_bytes'], disk['total_bytes'])

    def test_unavailable_load_average_returns_null(self) -> None:
        with patch.object(psutil, 'getloadavg', side_effect=OSError):
            self.assertIsNone(self.overview()['load'])

    def test_processes_require_authentication(self) -> None:
        self.assertEqual(self.client.get('/api/server/processes').status_code, 401)

    def test_process_limit_is_applied(self) -> None:
        response = self.client.get(
            '/api/server/processes?limit=2',
            headers=self.authorization_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.json()), 2)

    def test_process_limit_cannot_exceed_maximum(self) -> None:
        response = self.client.get(
            '/api/server/processes?limit=51',
            headers=self.authorization_headers(),
        )
        self.assertEqual(response.status_code, 422)

    def test_inaccessible_processes_do_not_break_endpoint(self) -> None:
        inaccessible = unittest.mock.Mock()
        inaccessible.cpu_percent.side_effect = psutil.AccessDenied(pid=123)
        with patch.object(psutil, 'process_iter', return_value=[inaccessible]):
            response = self.client.get(
                '/api/server/processes',
                headers=self.authorization_headers(),
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
