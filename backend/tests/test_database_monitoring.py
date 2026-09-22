import os
import secrets
import traceback
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import psutil
import pymysql
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.services.mysql_client import MysqlClient, MysqlClientError
from app.modules.database.services.dependencies import get_mysql_metrics_sampler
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


class MysqlConnectionFixture:
    """Exercise the real client/collector/sampler with driver-level responses."""

    def __init__(self, test: unittest.TestCase) -> None:
        self.results = {
            'status': [
                {'Variable_name': name, 'Value': value}
                for name, value in {
                    'Uptime': '3600', 'Threads_connected': '4', 'Threads_running': '1',
                    'Questions': '100', 'Slow_queries': '0',
                    'Innodb_buffer_pool_pages_total': '8',
                    'Innodb_buffer_pool_pages_free': '2',
                }.items()
            ],
            'variables': [
                {'Variable_name': name, 'Value': value}
                for name, value in {
                    'version': 'test-server', 'max_connections': '100', 'innodb_page_size': '16384',
                }.items()
            ],
            'processes': [
                {'Id': 7, 'User': 'application', 'db': 'app', 'Command': 'Query',
                 'Time': 2, 'Info': "SELECT * FROM orders WHERE email='private@example.test' AND id=42"},
                {'Id': 8, 'Command': 'Sleep'},
                {'Id': 9, 'Command': 'Query', 'Info': 'SHOW FULL PROCESSLIST'},
            ],
            'schemas': [],
            'tables': [],
        }
        self.cursor = MagicMock()
        self.cursor.__enter__.return_value = self.cursor
        self.cursor.execute.side_effect = self.execute
        self.connection = MagicMock()
        self.connection.cursor.return_value = self.cursor
        test.enterContext(patch(
            'app.modules.database.services.mysql_client.pymysql.connect',
            return_value=self.connection,
        ))

    def execute(self, sql, parameters):
        if sql.startswith('SHOW GLOBAL STATUS'):
            section = 'status'
        elif sql.startswith('SHOW GLOBAL VARIABLES'):
            section = 'variables'
        elif sql == 'SHOW FULL PROCESSLIST':
            section = 'processes'
        elif sql.lstrip().startswith('SELECT') and 'FROM information_schema.TABLES' in sql:
            section = 'schemas' if 'GROUP BY' in sql else 'tables'
        else:
            raise AssertionError('Unexpected monitoring statement')
        result = self.results[section]
        if isinstance(result, Exception):
            raise result
        self.cursor.fetchall.return_value = result


def make_sampler(configured=None, process_monitor=None):
    configured = configured or settings(mysql_enabled=True)
    return MysqlMetricsSampler(
        configured, MysqlClient(configured), MysqlMetricsCollector(),
        process_monitor or NoProcessMonitor(),
    )


class MysqlMetricsCollectorTests(unittest.TestCase):
    def test_counter_rates_and_resets(self) -> None:
        self.assertEqual(MysqlMetricsCollector.counter_rate(150, 100, 5), 10)
        self.assertIsNone(MysqlMetricsCollector.counter_rate(5, 100, 5))
        self.assertIsNone(MysqlMetricsCollector.counter_rate(5, None, 5))

    def test_connection_usage_handles_zero_and_is_bounded(self) -> None:
        self.assertEqual(MysqlMetricsCollector.connection_usage_percent(12, 151), 7.95)
        self.assertIsNone(MysqlMetricsCollector.connection_usage_percent(12, 0))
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

    def test_preview_handles_comments_unfinished_literals_and_truncation(self) -> None:
        for query in (
            "SELECT 'private--value'", "SELECT 'private#value'",
            "SELECT 'private/*value*/'", "SELECT 'private",
            'SELECT "private', 'SELECT `private`',
            "SELECT 1 /* private", "SELECT 'pri''vate'",
        ):
            with self.subTest(query=query):
                self.assertNotIn('private', MysqlClient.sanitize_query(query))
        self.assertEqual(MysqlClient.sanitize_query('SELECT 0xDEADBEEF, 12e3'), 'SELECT ?, ?')
        self.assertLessEqual(len(MysqlClient.sanitize_query('SELECT column, ' * 100)), 240)
        self.assertEqual(MysqlClient.sanitize_query("SELECT 'a\\'b'"), '[conteúdo sensível ocultado]')

    def test_connection_errors_do_not_expose_password_in_traceback(self) -> None:
        password = secrets.token_urlsafe(24)
        for code, status in ((1045, 'unavailable'), (2003, 'offline')):
            with self.subTest(code=code), patch(
                'app.modules.database.services.mysql_client.pymysql.connect',
                side_effect=pymysql.err.OperationalError(code, password),
            ):
                try:
                    MysqlClient(settings(mysql_password=password)).collect(include_catalog=True)
                except MysqlClientError as error:
                    self.assertEqual(error.status, status)
                    self.assertNotIn(password, str(error))
                    self.assertNotIn(password, traceback.format_exc())
                else:
                    self.fail('Expected a controlled connection error')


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

    def test_missing_counters_remain_null_and_zero_remains_zero(self) -> None:
        fixture = MysqlConnectionFixture(self)
        sampler = make_sampler()
        with patch('app.modules.database.services.mysql_metrics_sampler.time.monotonic', side_effect=[100, 105, 110]):
            sampler.sample_once()
            sampler.sample_once()
            overview = sampler.get_overview()
            self.assertEqual(overview.queries.per_second, 0)
            self.assertEqual(overview.queries.slow_queries_total, 0)
            self.assertIsNone(overview.queries.inserts_per_second)
            self.assertIsNone(overview.network.sent_bytes_per_second)
            fixture.results['status'] = []
            fixture.results['variables'] = []
            sampler.sample_once()
        overview = sampler.get_overview()
        self.assertEqual(overview.status, 'online')
        for section in ('server', 'connections', 'queries', 'network', 'buffer_pool'):
            self.assertTrue(all(value is None for value in getattr(overview, section).model_dump().values()), section)
        self.assertIsNone(sampler.get_timeseries().items[-1].connections)
        self.assertIsNone(sampler.get_timeseries().items[-1].queries_per_second)

    def test_global_sections_fail_independently_without_losing_processes(self) -> None:
        fixture = MysqlConnectionFixture(self)
        for section in ('status', 'variables'):
            with self.subTest(section=section):
                original = fixture.results[section]
                fixture.results[section] = pymysql.err.OperationalError(1227, 'denied')
                sampler = make_sampler()
                sampler.sample_once()
                overview = sampler.get_overview()
                self.assertEqual(overview.status, 'online')
                self.assertEqual(sampler.get_processes().status, 'available')
                if section == 'status':
                    self.assertIsNone(overview.connections.current)
                    self.assertEqual(overview.server.version, 'test-server')
                else:
                    self.assertEqual(overview.connections.current, 4)
                    self.assertIsNone(overview.server.version)
                fixture.results[section] = original

    def test_catalog_refresh_invalidates_previous_data_after_permission_loss(self) -> None:
        fixture = MysqlConnectionFixture(self)
        fixture.results['schemas'] = [{'schema': 'app', 'tables': 1, 'size_bytes': 0}]
        fixture.results['tables'] = [{'schema': 'app', 'table': 'orders', 'total_bytes': 0}]
        sampler = make_sampler()
        with patch('app.modules.database.services.mysql_metrics_sampler.time.monotonic', side_effect=[100, 105, 131]):
            sampler.sample_once()
            self.assertEqual(sampler.get_schemas().status, 'available')
            self.assertEqual(sampler.get_tables(None, 10).items[0].total_bytes, 0)
            self.assertIsNone(sampler.get_tables(None, 10).items[0].rows_estimate)
            fixture.results['schemas'] = pymysql.err.OperationalError(1142, 'denied')
            fixture.results['tables'] = []
            sampler.sample_once()
            self.assertEqual(sampler.get_schemas().status, 'available')  # Cached until refresh.
            sampler.sample_once()
        self.assertEqual(sampler.get_overview().status, 'online')
        for section in (sampler.get_schemas(), sampler.get_tables(None, 10)):
            self.assertEqual(section.status, 'unavailable')
            self.assertEqual(section.items, [])
        self.assertEqual(len(sampler.get_timeseries().items), 3)

    def test_process_permission_failure_is_isolated_and_empty_processlist_is_available(self) -> None:
        fixture = MysqlConnectionFixture(self)
        for result, status in ((pymysql.err.OperationalError(1227, 'denied'), 'unavailable'), ([], 'available')):
            with self.subTest(status=status):
                fixture.results['processes'] = result
                sampler = make_sampler()
                sampler.sample_once()
                self.assertEqual(sampler.get_overview().status, 'online')
                self.assertEqual(sampler.get_processes().status, status)
                self.assertEqual(sampler.get_processes().items, [])

    def test_os_process_failure_does_not_change_database_status(self) -> None:
        MysqlConnectionFixture(self)
        process_monitor = MagicMock()
        process_monitor.collect.side_effect = psutil.AccessDenied()
        sampler = make_sampler(process_monitor=process_monitor)
        with self.assertLogs('app.modules.database.services.mysql_metrics_sampler', level='WARNING'):
            sampler.sample_once()
        self.assertEqual(sampler.get_overview().status, 'online')
        self.assertIsNone(sampler.get_overview().process)

    def test_connection_lost_during_catalog_read_is_offline_and_clears_live_sections(self) -> None:
        fixture = MysqlConnectionFixture(self)
        sampler = make_sampler()
        with patch('app.modules.database.services.mysql_metrics_sampler.time.monotonic', side_effect=[100, 131, 136]):
            sampler.sample_once()
            fixture.results['tables'] = pymysql.err.OperationalError(2013, 'connection lost')
            sampler.sample_once()
            self.assertEqual(sampler.get_overview().status, 'offline')
            self.assertEqual(sampler.get_processes().status, 'unavailable')
            self.assertEqual(sampler.get_processes().items, [])
            self.assertEqual(sampler.get_tables(None, 10).status, 'unavailable')
            fixture.results['tables'] = []
            sampler.sample_once()
        self.assertEqual(sampler.get_overview().status, 'online')
        self.assertIsNone(sampler.get_overview().queries.per_second)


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
        self.application = application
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

    def test_least_privilege_api_keeps_overview_and_processes_available(self) -> None:
        fixture = MysqlConnectionFixture(self)
        password = secrets.token_urlsafe(24)
        configured = settings(mysql_enabled=True, mysql_password=password)
        for result in ([], pymysql.err.OperationalError(1142, password), pymysql.err.OperationalError(1044, password)):
            with self.subTest(result_type=type(result).__name__):
                fixture.results['schemas'] = fixture.results['tables'] = result
                sampler = make_sampler(configured)
                with self.assertNoLogs('app.modules.database', level='WARNING'):
                    sampler.sample_once()
                    sampler.sample_once()
                self.application.dependency_overrides[get_mysql_metrics_sampler] = lambda: sampler
                responses = {}
                for path in ('overview', 'timeseries', 'schemas', 'tables', 'processes'):
                    response = self.client.get(f'/api/database/{path}', headers=self.headers)
                    self.assertEqual(response.status_code, 200, path)
                    self.assertNotIn(password, response.text)
                    self.assertNotIn('private@example.test', response.text)
                    responses[path] = response.json()
                overview = responses['overview']
                self.assertEqual(overview['status'], 'online')
                self.assertEqual(overview['connections']['current'], 4)
                self.assertEqual(overview['connections']['usage_percent'], 4)
                self.assertEqual(overview['server']['uptime_seconds'], 3600)
                self.assertEqual(overview['buffer_pool']['total_bytes'], 131072)
                self.assertIsNone(overview['process'])
                self.assertEqual(responses['timeseries']['status'], 'online')
                self.assertEqual(len(responses['timeseries']['items']), 2)
                for section in ('schemas', 'tables'):
                    self.assertEqual(responses[section]['status'], 'unavailable')
                    self.assertEqual(responses[section]['items'], [])
                self.assertEqual(responses['processes']['status'], 'available')
                self.assertEqual(len(responses['processes']['items']), 1)
                self.assertEqual(responses['processes']['items'][0]['user'], 'application')
                self.assertEqual(responses['processes']['items'][0]['query_preview'], 'SELECT * FROM orders WHERE email=? AND id=?')

    def test_connection_failure_api_and_logs_do_not_expose_password(self) -> None:
        password = secrets.token_urlsafe(24)
        sampler = make_sampler(settings(mysql_enabled=True, mysql_password=password))
        self.application.dependency_overrides[get_mysql_metrics_sampler] = lambda: sampler
        with patch(
            'app.modules.database.services.mysql_client.pymysql.connect',
            side_effect=pymysql.err.OperationalError(1045, password),
        ), self.assertNoLogs('app.modules.database', level='WARNING'):
            sampler.sample_once()
        for path in ('overview', 'timeseries', 'schemas', 'tables', 'processes'):
            response = self.client.get(f'/api/database/{path}', headers=self.headers)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(password, response.text)
            self.assertEqual(response.json()['status'], 'unavailable')


if __name__ == '__main__':
    unittest.main()
