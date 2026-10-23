import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.core.state_store import StateStore
from app.modules.applications.entities.application import ApplicationDefinition, RuntimeDefinition
from app.modules.applications.services.usage_kind import usage_kind
from app.modules.applications.services.usage_ranking import rank_usage
from app.modules.requests.parsers.nginx_json_log_parser import NginxJsonLogParser
from app.modules.requests.repositories.nginx_access_log_repository import NginxAccessLogRepository
from app.modules.requests.services.reach_sketch import ReachSketch, reach_key
from app.modules.requests.services.usage_classification import is_popularity_request
from tests.test_requests_monitoring import event, log_line, matcher


class ReachSketchTests(unittest.TestCase):
    def test_shared_ip_remains_one_address_regardless_of_device_signal(self):
        sketch = ReachSketch()
        key = reach_key('stable-test-secret')
        sketch.add('198.51.100.11', key)
        sketch.add('198.51.100.11', key)
        self.assertEqual(sketch.estimate(), 1)

    def test_union_does_not_sum_daily_distinct_counts(self):
        key = reach_key('stable-test-secret')
        first, second = ReachSketch(), ReachSketch()
        for _ in range(500):
            first.add('198.51.100.11', key)
        second.add('198.51.100.11', key)
        self.assertEqual(first.estimate(), 1)
        first.merge(second)
        self.assertEqual(first.estimate(), 1)


class UsagePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = self.enterContext(TemporaryDirectory())
        self.path = Path(self.directory) / 'state.sqlite3'
        self.key = reach_key('stable-test-secret')
        self.store = StateStore(self.path, reach_key=self.key)
        self.when = datetime(2026, 10, 23, 13, tzinfo=timezone.utc)
        self.today = self.enterContext(patch('app.core.state_store.reporting_today', return_value='2026-10-23'))

    def ingest(self, events, offset=1):
        self.store.ingest_log(Path(self.directory) / 'access.log', 1, 1, offset, b'marker', events)

    def test_reach_prioritizes_80_addresses_over_500_requests_from_one(self):
        events = [event(application_id='single', timestamp=self.when, remote_addr='198.51.100.11') for _ in range(500)]
        events += [event(application_id='many', timestamp=self.when,
                         remote_addr=f'198.51.100.{index + 30}') for index in range(80) for _ in range(5)]
        self.ingest(events)
        result = StateStore(self.path, reach_key=self.key).usage_by_application(1)
        self.assertEqual(result['single']['requests'], 500)
        self.assertEqual(result['single']['reach_estimate'], 1)
        self.assertEqual(result['many']['requests'], 400)
        self.assertTrue(70 <= result['many']['reach_estimate'] <= 90)
        apps = [ApplicationDefinition(id=name, name=name, routes=('/app/',), sources=('nginx',),
                                      correlation_confidence=0.98) for name in ('single', 'many')]
        ranked = rank_usage(apps, result, {'coverage_ratio': 1, 'sufficient': True}, True, 'reach')
        self.assertEqual([item['application_id'] for item in ranked['most_used']], ['many', 'single'])
        volume = rank_usage(apps, result, {'coverage_ratio': 1, 'sufficient': True}, True, 'requests')
        self.assertEqual(volume['most_used'][0]['application_id'], 'single')
        with closing(sqlite3.connect(self.path)) as connection:
            data = connection.execute('SELECT sketch FROM daily_reach WHERE application_id=?', ('single',)).fetchone()[0]
            self.assertEqual(len(data), 1024)
            self.assertNotIn(b'198.51.100.11', data)
        self.assertNotIn(b'198.51.100.11', self.path.read_bytes())

    def test_restart_month_union_and_key_change(self):
        address = '198.51.100.18'
        self.ingest([event(timestamp=self.when - timedelta(days=1), remote_addr=address)], 1)
        self.ingest([event(timestamp=self.when, remote_addr=address)], 2)
        restarted = StateStore(self.path, reach_key=self.key)
        self.assertEqual(restarted.usage_by_application(1)['example-app']['reach_estimate'], 1)
        week = restarted.usage_by_application(7)['example-app']
        self.assertEqual(week['reach_estimate'], 1)
        self.assertEqual(week['active_days'], 2)
        self.assertEqual(restarted.usage_by_application(30)['example-app']['reach_estimate'], 1)
        self.assertIsNone(StateStore(self.path, reach_key=reach_key('changed-secret'))
                          .usage_by_application(7)['example-app']['reach_estimate'])

    def test_checkpoint_and_sketch_restart_together_without_duplicate(self):
        log = Path(self.directory) / 'nginx.log'
        log.write_text(log_line(timestamp=self.when.isoformat(), remote_addr='198.51.100.18') + '\n',
                       encoding='utf-8')
        NginxAccessLogRepository(True, log, 100, matcher(), state_store=self.store).refresh()
        reopened = StateStore(self.path, reach_key=self.key)
        NginxAccessLogRepository(True, log, 100, matcher(), state_store=reopened).refresh()
        totals = reopened.usage_by_application(1)['example-app']
        self.assertEqual(totals['requests'], 1)
        self.assertEqual(totals['reach_estimate'], 1)

    def test_missing_address_or_legacy_data_makes_reach_unavailable(self):
        self.ingest([event(timestamp=self.when, remote_addr=None)])
        self.assertIsNone(self.store.usage_by_application(1)['example-app']['reach_estimate'])
        legacy = StateStore(self.path)
        legacy.ingest_log(Path(self.directory) / 'other.log', 2, 2, 2, b'other',
                          [event(timestamp=self.when, remote_addr='198.51.100.20')])
        self.assertIsNone(self.store.usage_by_application(1)['example-app']['reach_estimate'])

    def test_coverage_requires_observed_source_checks(self):
        now = datetime(2026, 10, 23, 3, 55, tzinfo=timezone.utc)
        self.assertFalse(self.store.telemetry_observation_coverage(1, now)['sufficient'])
        for minute in range(0, 60, 5):
            self.store.record_telemetry_observation(datetime(2026, 10, 23, 3, minute, tzinfo=timezone.utc))
        coverage = self.store.telemetry_observation_coverage(1, now)
        self.assertEqual(coverage['coverage_ratio'], 1)
        self.assertTrue(coverage['sufficient'])
        self.assertTrue(StateStore(self.path, reach_key=self.key)
                        .telemetry_observation_coverage(1, now)['sufficient'])
        self.assertFalse(self.store.telemetry_observation_coverage(1, now, source_set='changed-log-set')['sufficient'])
        self.assertFalse(self.store.telemetry_observation_coverage(7, now)['sufficient'])
        short_retention = StateStore(self.path, hourly_retention_days=1, reach_key=self.key)
        self.assertFalse(short_retention.telemetry_observation_coverage(7, now)['sufficient'])


class UsageClassificationTests(unittest.TestCase):
    def test_private_real_api_request_is_relevant_and_crawler_is_not(self):
        self.assertTrue(is_popularity_request(event(remote_addr='10.0.0.8', uri='/api/orders')))
        self.assertFalse(is_popularity_request(event(remote_addr='10.0.0.8', uri='/api/health')))
        self.assertFalse(is_popularity_request(event(uri='/api/orders', user_agent='Googlebot/2.1')))

    def test_forwarded_header_is_not_used_as_a_client_identity(self):
        parser = NginxJsonLogParser()
        parsed = parser.parse(log_line(remote_addr='10.0.0.1', forwarded_for='198.51.100.30'))
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.remote_addr, '10.0.0.1')
        self.assertIsNone(parsed.forwarded_for)
        combined = parser.parse('10.0.0.8 - - [23/Oct/2026:10:00:00 -0300] '
                                '"GET /api/orders HTTP/1.1" 200 42 "-" "Googlebot/2.1"')
        self.assertFalse(is_popularity_request(combined))

    def test_zero_and_insufficient_are_separate_from_most_used(self):
        apps = [ApplicationDefinition(id=name, name=name, routes=('/app/',), sources=('nginx',),
                                      correlation_confidence=0.98) for name in ('active', 'idle')]
        apps.append(ApplicationDefinition('queue', 'orders-worker', RuntimeDefinition('pm2', ('orders-worker',))))
        self.assertEqual(usage_kind(apps[-1]), 'worker')
        self.assertEqual(usage_kind(ApplicationDefinition('api', 'orders-api', routes=('/api/',))), 'api')
        self.assertEqual(usage_kind(ApplicationDefinition('self', 'sentinel-api', routes=('/api/',))),
                         'infrastructure')
        result = rank_usage(apps, {'active': {'requests': 3, 'reach_estimate': 2, 'active_days': 1}},
                            {'coverage_ratio': 1, 'sufficient': True}, True, 'reach',
                            historically_observed_ids={'idle'})
        self.assertEqual([row['application_id'] for row in result['most_used']], ['active'])
        self.assertEqual([row['application_id'] for row in result['no_use_observed']], ['idle'])
        self.assertEqual(result['usage_kinds']['worker'], 1)
        partial = rank_usage(apps, {}, {'coverage_ratio': 0.2, 'sufficient': False}, True, 'reach')
        self.assertEqual(len(partial['insufficient_data']), 2)
        self.assertFalse(partial['no_use_observed'])
        partial_with_requests = rank_usage(apps, {'active': {'requests': 100, 'active_days': 1}},
                                           {'coverage_ratio': 0.2, 'sufficient': False}, True, 'requests')
        self.assertFalse(partial_with_requests['most_used'])
        self.assertEqual(len(partial_with_requests['insufficient_data']), 2)
