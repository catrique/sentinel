import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

from app.core.config import Settings
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.entities.mysql_sample import MysqlRawSample
from app.modules.database.services.mysql_client import MysqlClient, MysqlClientError
from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler


def settings(**values):
    defaults = dict(node_name='test', environment='test', username='tester',
                    password_hash='hash', secret_key='x' * 40, mysql_enabled=True)
    return Settings(_env_file=None, **(defaults | values))


class MysqlV2Tests(unittest.TestCase):
    def test_counter_rates_distinguish_initial_missing_zero_and_reset(self):
        rate = MysqlMetricsCollector.counter_rate
        self.assertIsNone(rate(100, None, 60))
        self.assertIsNone(rate(None, 10, 60))
        self.assertEqual(rate(100, 100, 60), 0)
        self.assertEqual(rate(160, 100, 60), 1)
        self.assertIsNone(rate(10, 100, 60))

    def test_overview_uses_status_and_variables(self):
        raw = MysqlRawSample(
            status={'Questions': '160', 'Threads_connected': '4', 'Threads_running': '1'},
            variables={'version': '8.0', 'max_connections': '100'},
            processes=(), processes_message='ok',
        )
        overview, _, point = MysqlMetricsCollector().build_overview(
            raw, previous_counters={'Questions': 100}, elapsed_seconds=60, process=None,
        )
        self.assertEqual(overview.status, 'online')
        self.assertEqual(overview.queries.per_second, 1)
        self.assertEqual(overview.connections.usage_percent, 4)
        self.assertIsNone(point.cpu_percent)

    def test_sql_text_masks_literals_and_sensitive_commands(self):
        self.assertEqual(MysqlClient.sanitize_query('SELECT 0xDEADBEEF, 12e3'), 'SELECT ?, ?')
        self.assertNotIn('private@example.test', MysqlClient.sanitize_query(
            "SELECT * FROM users WHERE email='private@example.test'"))
        self.assertEqual(MysqlClient.sanitize_query("SET PASSWORD='private'"),
                         '[conteúdo sensível ocultado]')

    def test_sql_sanitizer_preserves_identifiers_and_masks_only_literals(self):
        text = MysqlClient.sanitize_digest_text(
            "SELECT `sales`.`orders`.`email` FROM `sales`.`orders` "
            "WHERE `customer_id`=4821 AND email='private@example.test'"
        )
        self.assertIn('`sales`.`orders`.`email`', text)
        self.assertIn('`customer_id`=?', text)
        self.assertNotIn('private@example.test', text)

    def test_query_origin_requires_sentinel_signature(self):
        client = MysqlClient(settings())
        base = dict(schema='app', digest='x', executions=1, total_timer_ps=1)
        internal = client._normalize_digest(base | {
            'query_text': 'SELECT * FROM performance_schema.events_statements_summary_by_digest'
        })
        business = client._normalize_digest(base | {
            'query_text': 'SELECT * FROM `sales`.`orders` WHERE id = ?'
        })
        self.assertEqual(internal['origin'], 'sentinel')
        self.assertEqual(internal['source_confidence'], 'low')
        self.assertEqual(business['origin'], 'unidentified')
        self.assertIsNone(business['source_application'])
        self.assertEqual(business['endpoint'], 'Não identificado')

    def test_digest_converts_picoseconds_and_separates_commit(self):
        client = MysqlClient(settings(mysql_cost_threshold_ms=2))
        row = dict(schema='app', digest='a', query_text='SELECT * FROM orders WHERE id = ?',
                   executions=2, total_timer_ps=6_000_000_000,
                   average_timer_ps=3_000_000_000, max_timer_ps=4_000_000_000,
                   rows_examined=20, rows_sent=2)
        normal = client._normalize_digest(row)
        self.assertEqual(normal['timing']['total_ms'], 6)
        self.assertEqual(normal['timing']['average_ms'], 3)
        self.assertEqual(normal['rows']['examined'], 20)
        self.assertTrue(normal['high_cost'])
        self.assertFalse(normal['transactional'])
        self.assertTrue(client._normalize_digest(row | {'query_text': 'COMMIT'})['transactional'])

    def test_digest_identifies_tables_with_aliases_joins_and_dml(self):
        cte_query = 'WITH active AS (SELECT id FROM users) SELECT * FROM active'
        self.assertEqual(MysqlClient._statement_type(cte_query), 'SELECT')
        self.assertEqual(MysqlClient._query_tables(cte_query), ['users'])
        self.assertEqual(MysqlClient._query_tables(
            'SELECT a.id FROM betha_responses AS a JOIN users u ON u.id=a.user_id'),
            ['betha_responses', 'users'])
        self.assertEqual(MysqlClient._query_tables('UPDATE betha_responses SET status = ?'),
                         ['betha_responses'])
        self.assertEqual(MysqlClient._query_tables('INSERT INTO betha_responses VALUES (?)'),
                         ['betha_responses'])

    def test_digest_tables_distinguish_tableless_and_unidentified(self):
        self.assertEqual(MysqlClient._query_tables('COMMIT'), [])
        self.assertEqual(MysqlClient._query_tables('SELECT 1'), [])
        self.assertIsNone(MysqlClient._query_tables('[query indisponível]'))

    def test_parser_failure_does_not_invalidate_query_digest(self):
        client = MysqlClient(settings())
        with patch('app.modules.database.services.mysql_client.sqlglot.parse_one', side_effect=RuntimeError('parser failure')):
            digest = client._normalize_digest({'query_text': 'SELECT * FROM orders', 'executions': 1})
        self.assertEqual(digest['statement_type'], 'SELECT')
        self.assertIsNone(digest['tables'])
        self.assertEqual(digest['executions'], 1)

    def test_digest_timestamps_have_utc_offset_for_frontend_conversion(self):
        client = MysqlClient(settings())
        with patch('app.modules.database.services.mysql_client.pymysql.connect') as connect:
            client._connection()
        self.assertEqual(connect.call_args.kwargs['init_command'], "SET time_zone = '+00:00'")
        naive = datetime(2026, 10, 23, 14, 55, 1)
        digest = client._normalize_digest({'query_text': 'SELECT ?', 'last_seen': naive, 'first_seen': naive})
        self.assertEqual(digest['last_execution_at'], naive.replace(tzinfo=timezone.utc))
        self.assertEqual(digest['last_seen'].isoformat(), '2026-10-23T14:55:01+00:00')
        aware = datetime(2026, 10, 23, 11, 55, 1, tzinfo=timezone(-timedelta(hours=3)))
        self.assertIs(client._utc_timestamp(aware), aware)

    def test_sampler_reads_cached_snapshots_without_client_calls(self):
        client = Mock()
        process = Mock()
        sampler = MysqlMetricsSampler(settings(), client, MysqlMetricsCollector(), process)
        sampler.get_overview()
        sampler.get_processes()
        sampler.get_query_digests()
        client.assert_not_called()

    def test_summary_and_ranking_fail_independently(self):
        client = Mock()
        client.collect.return_value = MysqlRawSample(
            status={'Threads_connected': '1'}, variables={'version': '8.0'},
            processes=(), processes_message='ok',
        )
        client.collect_ranking.return_value = None
        process = Mock()
        process.collect.return_value = None
        sampler = MysqlMetricsSampler(settings(), client, MysqlMetricsCollector(), process)
        sampler.sample_once()
        sampler.rank_once()
        self.assertEqual(sampler.get_overview().status, 'online')
        self.assertEqual(sampler.get_query_digests().status, 'unavailable')
        self.assertIn('Performance Schema falhou', sampler.get_query_digests().message)
        self.assertEqual(client.collect.call_count, 1)
        self.assertEqual(client.collect_ranking.call_count, 1)

    def test_connection_error_never_exposes_password(self):
        secret = 'do-not-expose-this-password'
        client = MysqlClient(settings(mysql_password=secret))
        with patch('app.modules.database.services.mysql_client.pymysql.connect',
                   side_effect=OSError(secret)):
            with self.assertRaises(MysqlClientError) as caught:
                client.collect()
        self.assertNotIn(secret, str(caught.exception))

    def test_ranking_sorts_nontransactional_queries(self):
        client = Mock()
        client.collect_ranking.return_value = ([
            dict(digest='a', query='COMMIT', schema=None, transactional=True,
                 statement_type='COMMIT', executions=1,
                 timing={'total_ms': 100}, rows={'examined': 0}, errors=0),
            dict(digest='b', query='SELECT ?', schema=None, transactional=False,
                 statement_type='SELECT', executions=1,
                 timing={'total_ms': 50}, rows={'examined': 9}, errors=0),
        ], False)
        sampler = MysqlMetricsSampler(settings(), client, MysqlMetricsCollector(), Mock())
        sampler.rank_once()
        response = sampler.get_query_digests()
        self.assertEqual(response.total, 1)
        self.assertEqual(response.items[0].digest, 'b')
        self.assertEqual(response.transactional_items[0].digest, 'a')

    def test_empty_ranking_and_stale_snapshot_are_reported_distinctly(self):
        client = Mock()
        client.collect_ranking.return_value = ([], False)
        sampler = MysqlMetricsSampler(settings(), client, MysqlMetricsCollector(), Mock())
        sampler.rank_once()
        empty = sampler.get_query_digests()
        self.assertEqual(empty.status, 'available')
        self.assertIn('nenhum digest', empty.message)
        sampler._ranking_at = datetime.now(timezone.utc) - timedelta(seconds=sampler.ranking_interval_seconds * 3)
        stale = sampler.get_query_digests()
        self.assertEqual(stale.status, 'unavailable')
        self.assertIn('desatualizado', stale.message)
        client.collect_ranking.return_value = None
        client.last_ranking_issue = 'query_failed'
        sampler.rank_once()
        failed = sampler.get_query_digests()
        self.assertEqual(failed.status, 'unavailable')
        self.assertIn('Snapshot válido anterior', failed.message)

    def test_average_top_ten_can_be_outside_total_top_500(self):
        class Cursor:
            description = [('DIGEST_TEXT',), ('COUNT_STAR',), ('SUM_TIMER_WAIT',),
                           ('AVG_TIMER_WAIT',), ('SCHEMA_NAME',), ('DIGEST',)]
            statements = []
            current = ''

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def execute(self, sql, *_):
                self.current = sql
                self.statements.append(sql)

            def fetchall(self):
                if 'ORDER BY SUM_TIMER_WAIT' in self.current:
                    return [dict(digest=f'total-{index}', schema='app', query_text='SELECT ?',
                                 executions=1, total_timer_ps=1_000_000_000_000-index,
                                 average_timer_ps=1_000_000_000)
                            for index in range(501)]
                if 'ORDER BY AVG_TIMER_WAIT' in self.current:
                    return [dict(digest='slow-average', schema='app', query_text='SELECT ?',
                                 executions=1, total_timer_ps=10_000_000_000,
                                 average_timer_ps=10_000_000_000)]
                return []

        class Connection:
            def __init__(self, cursor):
                self._cursor = cursor

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def cursor(self):
                return self._cursor

        client = MysqlClient(settings())
        cursor = Cursor()
        client._connection = lambda: Connection(cursor)
        with patch('app.modules.database.services.mysql_client.sqlglot.parse_one',
                   side_effect=RuntimeError('unsupported normalized digest')):
            result = client.collect_ranking()
        self.assertIsNotNone(result)
        rows, limited = result
        self.assertTrue(limited)
        self.assertEqual(len(rows), 501)
        sampler = MysqlMetricsSampler(settings(), Mock(), MysqlMetricsCollector(), Mock())
        sampler.client.collect_ranking.return_value = result
        sampler.rank_once()
        response = sampler.get_query_digests(sort='average_ms', page_size=10)
        self.assertEqual(response.items[0].digest, 'slow-average')
        self.assertEqual(sum('ORDER BY' in sql for sql in cursor.statements), 3)
        self.assertTrue(all('LIMIT %s' in sql for sql in cursor.statements if 'ORDER BY' in sql))


if __name__ == '__main__':
    unittest.main()
