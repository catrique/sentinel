import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from app.modules.requests.repositories.nginx_access_log_repository import NginxAccessLogRepository
from app.modules.requests.services.ignored_request_paths import IgnoredRequestPaths
from app.modules.requests.services.request_statistics import RequestStatistics
from tests.test_requests_monitoring import log_line, matcher


class IgnoredRequestPathsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.paths = IgnoredRequestPaths.from_config({'telemetry': {
            'ignored_path_prefixes': ['/sentinel/', '/sentinel-api/', '/example-app/internal/'],
        }})
        self.log_path = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'access.jsonl'

    def repository(self, paths=None):
        return NginxAccessLogRepository(True, self.log_path, 100, matcher(), ignored_paths=paths)

    def test_prefix_boundaries_and_missing_config(self) -> None:
        for path in ('/sentinel', '/sentinel/', '/sentinel/assets/app.js', '/sentinel-api',
                     '/sentinel-api/', '/sentinel-api/api/status', '/sentinel-api/api/database/overview',
                     '/sentinel-api?check=true'):
            with self.subTest(path=path):
                self.assertTrue(self.paths.matches(path))
        for path in ('/sentinel-other', '/sentinel-api-v2', '/foo-desconhecido', '/Sentinel-api/status'):
            with self.subTest(path=path):
                self.assertFalse(self.paths.matches(path))
        self.assertFalse(IgnoredRequestPaths.from_config({}).matches('/sentinel/'))
        self.assertTrue(IgnoredRequestPaths(('/health',)).matches('/health/live'))
        self.assertFalse(IgnoredRequestPaths(('/health',)).matches('/healthy'))

    def test_technical_events_remain_in_raw_traffic_but_not_popularity(self) -> None:
        now = datetime.now(timezone.utc)
        records = [
            log_line(timestamp=now.isoformat(), uri='/example-app/items/1', status=200, request_time=0.1),
            log_line(timestamp=now.isoformat(), uri='/foo-desconhecido', status=404, request_time=0.2),
            *[log_line(timestamp=now.isoformat(), uri=uri, status=500,
                       request_time=99, remote_addr='203.0.113.99') for uri in (
                '/sentinel-api/api/status', '/sentinel/', '/example-app/internal/metrics',
            )],
        ]
        self.log_path.write_text('\n'.join(records) + '\n', encoding='utf-8')
        original = self.log_path.read_bytes()
        snapshot = self.repository(self.paths).refresh()
        self.assertEqual(len(snapshot.events), 5)
        self.assertEqual(snapshot.events[1].application_name, 'Não identificado')
        overview = RequestStatistics.overview(snapshot.events, now)
        self.assertEqual(overview['requests']['today'], 5)
        self.assertEqual(overview['status_groups']['5xx'], 3)
        self.assertEqual(sum(event.use_for_popularity for event in snapshot.events), 2)
        endpoints = RequestStatistics.endpoint_statistics(snapshot.events, period='1h', application_id=None, limit=100, sort='requests', now=now)
        self.assertEqual(sum(item['requests'] for item in endpoints), 5)
        errors = RequestStatistics.errors(snapshot.events, period='1h', application_id=None, limit=100, now=now)
        self.assertEqual({item['status'] for item in errors}, {404, 500})
        recent = RequestStatistics.recent(snapshot.events, application_id=None, method=None, status=None, ip=None, path=None, limit=100)
        self.assertEqual(len(recent), 5)
        buckets = RequestStatistics.timeseries(snapshot.events, period='1h', bucket='minute', now=now)
        self.assertEqual(sum(item['requests'] for item in buckets), 5)
        application = RequestStatistics.application_telemetry(tuple(event for event in snapshot.events if event.application_id == 'example-app'), now)
        self.assertEqual(application['requests_today'], 2)
        self.assertEqual(application['status_5xx'], 1)
        self.assertEqual(self.log_path.read_bytes(), original)

    def test_restart_append_and_reload_preserve_technical_classification(self) -> None:
        self.log_path.write_text(log_line(uri='/sentinel-api/api/status') + '\n' + log_line() + '\n', encoding='utf-8')
        self.assertEqual(len(self.repository().refresh().events), 2)
        restarted = self.repository(self.paths)
        self.assertEqual(len(restarted.refresh().events), 2)
        with self.log_path.open('a', encoding='utf-8') as log:
            log.write(log_line(uri='/sentinel/assets/app.js') + '\n')
            log.write(log_line(uri='/sentinel-other') + '\n')
        self.assertEqual(len(restarted.refresh().events), 4)
        self.assertEqual(len(restarted.refresh().events), 4)
        self.log_path.write_text(log_line(uri='/sentinel/') + '\n', encoding='utf-8')
        snapshot = restarted.refresh()
        self.assertEqual(len(snapshot.events), 5)
        self.assertTrue(snapshot.telemetry_active)


if __name__ == '__main__':
    unittest.main()
