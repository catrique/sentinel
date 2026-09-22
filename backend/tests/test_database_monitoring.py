import os
import secrets
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.services.mysql_client import MysqlClient, MysqlClientError
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler


class OfflineClient:
    def collect(self, *, include_catalog: bool):
        raise MysqlClientError('offline', 'Não foi possível conectar ao servidor MySQL.')


class NoProcessMonitor:
    def collect(self):
        return None


def settings(**overrides) -> Settings:
    values = {
        'node_name': 'test-node',
        'environment': 'test',
        'username': 'test-user',
        'password_hash': 'hash',
        'secret_key': 'x' * 40,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


class MysqlMetricsCollectorTests(unittest.TestCase):
    def test_counter_rates_and_resets(self) -> None:
        self.assertEqual(MysqlMetricsCollector.counter_rate(150, 100, 5), 10)
        self.assertIsNone(MysqlMetricsCollector.counter_rate(5, 100, 5))
        self.assertIsNone(MysqlMetricsCollector.counter_rate(5, None, 5))

    def test_connection_usage_handles_zero_and_is_bounded(self) -> None:
        self.assertEqual(MysqlMetricsCollector.connection_usage_percent(12, 151), 7.95)
        self.assertEqual(MysqlMetricsCollector.connection_usage_percent(12, 0), 0)
        self.assertEqual(MysqlMetricsCollector.connection_usage_percent(200, 100), 100)


class MysqlClientSafetyTests(unittest.TestCase):
    def test_internal_schemas_are_filtered(self) -> None:
        rows = [
            {'schema': 'mysql', 'tables': 10, 'size_bytes': 100},
            {'schema': 'application', 'tables': 2, 'size_bytes': 50},
        ]
        self.assertEqual(
            [item['schema'] for item in MysqlClient.filter_internal_schemas(rows)],
            ['application'],
        )

    def test_query_preview_redacts_literals_and_credentials(self) -> None:
        self.assertEqual(
            MysqlClient.sanitize_query("SELECT * FROM users WHERE email='person@example.test' AND id=42"),
            'SELECT * FROM users WHERE email=? AND id=?',
        )
        self.assertEqual(
            MysqlClient.sanitize_query("SET PASSWORD='secret-value'"),
            '[conteúdo sensível ocultado]',
        )


class MysqlMetricsSamplerTests(unittest.TestCase):
    def test_connection_failure_produces_controlled_offline_snapshot(self) -> None:
        sampler = MysqlMetricsSampler(
            settings(mysql_enabled=True),
            OfflineClient(),  # type: ignore[arg-type]
            MysqlMetricsCollector(),
            NoProcessMonitor(),  # type: ignore[arg-type]
        )
        sampler.sample_once()
        snapshot = sampler.get_overview()
        self.assertEqual(snapshot.status, 'offline')
        self.assertNotIn('password', snapshot.message.casefold())


class DatabaseEndpointsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.password = secrets.token_urlsafe(24)
        cls.password_hash = hash_password(cls.password)
        cls.secret_key = secrets.token_urlsafe(48)
        from app.main import create_app

        cls.create_app = staticmethod(create_app)

    def setUp(self) -> None:
        root = Path(self.enterContext(TemporaryDirectory()))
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
            'SENTINEL_APPS_CONFIG': str(root / 'apps.yml'),
            'SENTINEL_MYSQL_ENABLED': 'false',
        }
        self.enterContext(patch.dict(os.environ, environment, clear=True))
        configured = Settings(_env_file=None)
        self.enterContext(patch('app.main.get_settings', return_value=configured))
        application = self.create_app()
        application.dependency_overrides[get_settings] = lambda: configured
        self.client = self.enterContext(
            TestClient(application, base_url='http://localhost', client=('10.1.13.19', 12345))
        )
        login = self.client.post(
            '/api/auth/token', json={'username': 'test-user', 'password': self.password}
        )
        self.headers = {'Authorization': f"Bearer {login.json()['access_token']}"}

    def test_endpoints_require_authentication_and_disabled_state_is_safe(self) -> None:
        self.assertEqual(self.client.get('/api/database/overview').status_code, 401)
        for path in ('overview', 'timeseries', 'schemas', 'tables', 'processes'):
            response = self.client.get(f'/api/database/{path}', headers=self.headers)
            self.assertEqual(response.status_code, 200, path)
        self.assertEqual(
            self.client.get('/api/database/overview', headers=self.headers).json()['status'],
            'disabled',
        )


if __name__ == '__main__':
    unittest.main()
