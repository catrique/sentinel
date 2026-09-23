import os
import secrets
import traceback
import unittest
from decimal import Decimal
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
from app.modules.database.services.mysql_process_monitor import MysqlProcessMonitor
from app.modules.database.services.mysql_values import optional_integer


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
            'columns': [],
            'indexes': [],
        }
        self.cursor = MagicMock()
        self.cursor.__enter__.return_value = self.cursor
        self.cursor.execute.side_effect = self.execute
        self.connection = MagicMock()
        self.connection.cursor.return_value = self.cursor
        self.connect = test.enterContext(patch(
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
        elif sql.lstrip().startswith('SELECT') and 'FROM information_schema.COLUMNS' in sql:
            section = 'columns'
        elif sql.lstrip().startswith('SELECT') and 'FROM information_schema.STATISTICS' in sql:
            section = 'indexes'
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
        self.assertEqual(overview.status, 'unavailable')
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
        with self.assertLogs('app.modules.database', level='WARNING'):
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


class MysqlExpandedObservabilityTests(unittest.TestCase):
    def test_schema_size_fields_are_preserved_from_aggregate_query(self) -> None:
        fixture = MysqlConnectionFixture(self)
        fixture.results['schemas'] = [{
            'schema': 'app', 'tables': 3, 'data_bytes': 100,
            'index_bytes': 40, 'total_bytes': 140, 'data_free_bytes': 8,
        }]
        sampler = make_sampler()
        sampler.sample_once()
        schema = sampler.get_schemas().items[0]
        self.assertEqual((schema.tables, schema.data_bytes, schema.index_bytes), (3, 100, 40))
        self.assertEqual((schema.total_bytes, schema.data_free_bytes), (140, 8))
        schema_sql = next(
            call.args[0] for call in fixture.cursor.execute.call_args_list
            if 'GROUP BY' in call.args[0]
        )
        self.assertIn('SUM(DATA_LENGTH)', schema_sql)
        self.assertIn('SUM(INDEX_LENGTH)', schema_sql)

    def test_table_sort_and_pagination_happen_before_response(self) -> None:
        fixture = MysqlConnectionFixture(self)
        fixture.results['tables'] = [
            {'schema': 'app', 'table': 'zeta', 'total_bytes': 30},
            {'schema': 'app', 'table': 'alpha', 'total_bytes': 10},
            {'schema': 'app', 'table': 'middle', 'total_bytes': 20},
        ]
        sampler = make_sampler()
        sampler.sample_once()
        response = sampler.get_tables(sort='table', direction='asc', page=2, limit=1)
        self.assertEqual(response.total, 3)
        self.assertEqual(response.total_pages, 3)
        self.assertEqual(response.items[0].table, 'middle')

    def test_performance_schema_timer_is_converted_from_picoseconds(self) -> None:
        self.assertEqual(MysqlClient.performance_schema_timer_to_ms(3_800_000_000), 3.8)
        self.assertIsNone(MysqlClient.performance_schema_timer_to_ms(None))

    def test_digest_text_is_defensively_sanitized(self) -> None:
        digest = MysqlClient._normalize_digest({
            'query_text': "SELECT * FROM users WHERE cpf='12345678900' AND id=42",
            'executions': 2,
        })
        self.assertEqual(digest['query'], 'SELECT * FROM users WHERE cpf=? AND id=?')
        self.assertNotIn('12345678900', digest['query'])

    def test_missing_digest_capability_does_not_drop_overview(self) -> None:
        MysqlConnectionFixture(self)
        sampler = make_sampler()
        sampler.sample_once()
        with patch.object(sampler._client, 'collect_query_digests', return_value=None):
            response = sampler.get_query_digests(
                search=None, schema=None, sort='total_ms', direction='desc',
                page=1, page_size=25, errors_only=False,
            )
        self.assertEqual(response.status, 'unavailable')
        self.assertEqual(sampler.get_overview().status, 'online')

    def test_processlist_classifies_sleep_separately_from_execution(self) -> None:
        MysqlConnectionFixture(self)
        sampler = make_sampler()
        sampler.sample_once()
        processes = {item.id: item for item in sampler.get_processes().items}
        self.assertEqual(processes[7].category, 'executing')
        self.assertEqual(processes[8].category, 'sleep')
        self.assertIsNone(processes[8].query_preview)

    def test_digest_filters_and_sort_are_forwarded_to_bounded_query(self) -> None:
        MysqlConnectionFixture(self)
        sampler = make_sampler()
        sampler.sample_once()
        parameters = {
            'search': 'orders', 'schema': 'app', 'sort': 'errors',
            'direction': 'desc', 'page': 2, 'page_size': 25,
            'errors_only': True,
        }
        with patch.object(
            sampler._client, 'collect_query_digests', return_value=((), 0)
        ) as collect:
            response = sampler.get_query_digests(**parameters)
        collect.assert_called_once_with(**parameters)
        self.assertEqual((response.page, response.page_size), (2, 25))

    def test_missing_table_io_degrades_only_that_section(self) -> None:
        MysqlConnectionFixture(self)
        sampler = make_sampler()
        sampler.sample_once()
        with patch.object(sampler._client, 'collect_table_activity', return_value=None):
            response = sampler.get_table_activity(
                search=None, schema=None, sort='operations', direction='desc',
                page=1, page_size=25,
            )
        self.assertEqual(response.status, 'unavailable')
        self.assertEqual(sampler.get_processes().status, 'available')
        self.assertEqual(sampler.get_overview().status, 'online')


class MysqlRealResponseTests(unittest.TestCase):
    def test_dict_cursor_values_case_nulls_and_partial_processlist(self) -> None:
        fixture = MysqlConnectionFixture(self)
        cursor = pymysql.cursors.DictCursor(None)
        cursor._fields = ['VARIABLE_NAME', 'value']
        fixture.results['status'] = [cursor._conv_row(row) for row in (
            ('UPTIME', '302123'), ('threads_CONNECTED', Decimal('12')),
            ('Threads_running', ''), ('Aborted_connects', None),
            ('Questions', 'OFF'), ('Queries', '1829382'), ('Slow_queries', '0'),
            ('Innodb_buffer_pool_pages_total', '8'), ('Innodb_buffer_pool_pages_free', '9'),
            ('Innodb_page_size', '16384'), ('Com_insert', 'ON'),
        )]
        fixture.results['variables'] = [cursor._conv_row(row) for row in (
            ('VERSION', b'8.4-test'), ('MAX_CONNECTIONS', 100),
        )]
        fixture.results['processes'] = [{'ID': 5, 'COMMAND': 'Query', 'INFO': b'SELECT 42', 'TIME': None}]
        sampler = make_sampler()
        with patch('app.modules.database.services.mysql_metrics_sampler.time.monotonic', side_effect=[100, 105]), self.assertLogs('app.modules.database', level='WARNING') as logs:
            sampler.sample_once()
            sampler.sample_once()
        overview = sampler.get_overview()
        self.assertEqual(overview.status, 'online')
        self.assertEqual(overview.server.uptime_seconds, 302123)
        self.assertEqual(overview.connections.current, 12)
        self.assertEqual(overview.connections.usage_percent, 12)
        self.assertIsNone(overview.connections.running)
        self.assertIsNone(overview.connections.aborted)
        self.assertEqual(overview.queries.per_second, 0)  # Valid Queries fallback.
        self.assertIsNone(overview.queries.inserts_per_second)
        self.assertEqual(overview.queries.slow_queries_total, 0)
        self.assertEqual(overview.buffer_pool.total_bytes, 131072)
        self.assertIsNone(overview.buffer_pool.usage_percent)
        self.assertEqual(len(logs.output), 1)  # Unchanged inconsistency does not spam.
        process = next(item for item in sampler.get_processes().items if item.id == 5)
        self.assertEqual(process.id, 5)
        self.assertEqual(process.query_preview, 'SELECT ?')
        self.assertIsNone(process.running_seconds)
        self.assertIsNotNone(overview.sampled_at.tzinfo)
        self.assertIs(fixture.connect.call_args.kwargs['cursorclass'], pymysql.cursors.DictCursor)
        self.assertTrue(fixture.connect.call_args.kwargs['autocommit'])
        self.assertNotIn('database', fixture.connect.call_args.kwargs)
        for invalid in (None, '', 'ON', 'OFF', '-1', '1.5', 'NaN', float('inf'), True):
            with self.subTest(value=invalid):
                self.assertIsNone(optional_integer(invalid))

    def test_tuple_rows_use_description_and_malformed_rows_are_isolated(self) -> None:
        fixture = MysqlConnectionFixture(self)
        fixture.cursor.description = [('Variable_name',), ('Value',)]
        fixture.results['status'] = [('Uptime', '123'), object(), ('Threads_connected', '2')]
        fixture.results['schemas'] = TypeError('sensitive application SQL')
        sampler = make_sampler()
        with self.assertLogs('app.modules.database', level='WARNING') as logs:
            sampler.sample_once()
        self.assertEqual(sampler.get_overview().status, 'online')
        self.assertEqual(sampler.get_overview().server.uptime_seconds, 123)
        self.assertEqual(sampler.get_schemas().status, 'unavailable')
        self.assertIn('global_status.rows', '\n'.join(logs.output))
        self.assertIn('catalog.schemas', '\n'.join(logs.output))
        self.assertNotIn('sensitive application SQL', '\n'.join(logs.output))

    def test_missing_rsa_dependency_reports_connection_stage_safely_and_recovers(self) -> None:
        from pymysql import _auth

        fixture = MysqlConnectionFixture(self)
        password = secrets.token_urlsafe(24)
        try:
            with patch.object(_auth, '_have_cryptography', False):
                _auth.sha2_rsa_encrypt(password.encode(), b'salt', b'unused-key')
        except RuntimeError as error:
            missing_dependency = error
        fixture.connect.side_effect = [missing_dependency, missing_dependency, fixture.connection]
        process_monitor = MagicMock()
        from app.modules.database.queries.database_schema import MysqlProcessMetrics
        process_monitor.collect.return_value = MysqlProcessMetrics(pid=12, name='mysqld', memory_bytes=4096)
        sampler = make_sampler(settings(mysql_enabled=True, mysql_password=password), process_monitor)
        with self.assertLogs('app.modules.database', level='INFO') as logs:
            sampler.sample_once()
            self.assertEqual(sampler.get_overview().status, 'unavailable')
            self.assertEqual(sampler.get_overview().process.memory_bytes, 4096)
            sampler.sample_once()
            sampler.sample_once()
        self.assertEqual(sampler.get_overview().status, 'online')
        output = '\n'.join(logs.output)
        self.assertEqual(output.count('operation=connection failed'), 1)
        self.assertIn('RuntimeError', output)
        self.assertIn('cryptography', output)
        self.assertIn('operation=connection recovered', output)
        self.assertNotIn(password, output)
        self.assertNotIn('cryptography', sampler.get_overview().model_dump_json())

    def test_sampler_loop_survives_unexpected_error_without_logging_secrets(self) -> None:
        sampler = make_sampler()
        password = secrets.token_urlsafe(24)
        error = TypeError(f'mysql://user:{password}@localhost Authorization: private-value')
        with patch.object(sampler, 'sample_once', side_effect=[error, None]) as collect, patch.object(
            sampler._stop_event, 'wait', side_effect=[False, True],
        ), self.assertLogs('app.modules.database', level='INFO') as logs:
            sampler._run()
        self.assertEqual(collect.call_count, 2)
        self.assertEqual(sampler.get_overview().status, 'unavailable')
        output = '\n'.join(logs.output)
        self.assertIn('operation=sampler', output)
        self.assertIn('TypeError', output)
        self.assertNotIn(password, output)
        self.assertNotIn('Authorization', output)
        self.assertNotIn('mysql://', output)


class MysqlProcessMonitorTests(unittest.TestCase):
    @staticmethod
    def process(pid, name, parent=1, started=100):
        process = MagicMock()
        process.pid = pid
        process.name.return_value = name
        process.exe.return_value = '/usr/sbin/' + name
        process.ppid.return_value = parent
        process.create_time.return_value = started
        process.is_running.return_value = True
        process.cpu_percent.side_effect = [0.0, 24.5]
        process.memory_info.return_value.rss = 4096
        return process

    def test_configured_names_first_cpu_and_partial_memory(self) -> None:
        for name in ('mysqld', 'mariadbd', 'customdb'):
            with self.subTest(name=name):
                process = self.process(20, name.upper() + '.exe')
                monitor = MysqlProcessMonitor([name])
                with patch('app.modules.database.services.mysql_process_monitor.psutil.process_iter', return_value=[process]):
                    first = monitor.collect()
                    self.assertEqual(first.name, name)
                    self.assertIsNone(first.cpu_percent)
                    self.assertEqual(first.memory_bytes, 4096)
                    process.memory_info.side_effect = psutil.AccessDenied(pid=20)
                    with self.assertLogs('app.modules.database', level='WARNING'):
                        second = monitor.collect()
                self.assertEqual(second.pid, 20)
                self.assertEqual(second.cpu_percent, 24.5)
                self.assertIsNone(second.memory_bytes)
                process.cmdline.assert_not_called()
                process.environ.assert_not_called()

    def test_executable_fallback_deterministic_parent_selection_and_exit(self) -> None:
        parent = self.process(30, 'mysqld', started=200)
        parent.name.side_effect = psutil.AccessDenied(pid=30)
        child = self.process(10, 'mysqld', parent=30, started=201)
        other = self.process(40, 'mariadbd', started=300)
        monitor = MysqlProcessMonitor(['mysqld', 'mariadbd'])
        with patch('app.modules.database.services.mysql_process_monitor.psutil.process_iter', side_effect=[
            [other, child, parent], [other],
        ]):
            self.assertEqual(monitor.collect().pid, 30)
            parent.is_running.return_value = False
            replacement = monitor.collect()
        self.assertEqual(replacement.pid, 40)
        self.assertIsNone(replacement.cpu_percent)
        self.assertEqual(replacement.name, 'mariadbd')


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
        for path in ('overview', 'timeseries', 'schemas', 'tables', 'processes', 'query-digests', 'table-activity'):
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
                with self.assertLogs('app.modules.database', level='INFO') as logs:
                    sampler.sample_once()
                    sampler.sample_once()
                self.assertNotIn(password, '\n'.join(logs.output))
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
                self.assertEqual(len(responses['processes']['items']), 2)
                process = next(item for item in responses['processes']['items'] if item['id'] == 7)
                self.assertEqual(process['user'], 'application')
                self.assertEqual(process['query_preview'], 'SELECT * FROM orders WHERE email=? AND id=?')

    def test_connection_failure_api_and_logs_do_not_expose_password(self) -> None:
        password = secrets.token_urlsafe(24)
        sampler = make_sampler(settings(mysql_enabled=True, mysql_password=password))
        self.application.dependency_overrides[get_mysql_metrics_sampler] = lambda: sampler
        with patch(
            'app.modules.database.services.mysql_client.pymysql.connect',
            side_effect=pymysql.err.OperationalError(1045, password),
        ), self.assertLogs('app.modules.database', level='WARNING') as logs:
            sampler.sample_once()
        self.assertNotIn(password, '\n'.join(logs.output))
        for path in ('overview', 'timeseries', 'schemas', 'tables', 'processes'):
            response = self.client.get(f'/api/database/{path}', headers=self.headers)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(password, response.text)
            self.assertEqual(response.json()['status'], 'unavailable')


if __name__ == '__main__':
    unittest.main()
