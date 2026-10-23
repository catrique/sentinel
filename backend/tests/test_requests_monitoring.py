import json
import os
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.reporting_time import local_day
from app.core.security import hash_password
from app.modules.requests.entities.request_event import RequestEvent
from app.modules.requests.parsers.nginx_json_log_parser import NginxJsonLogParser
from app.modules.requests.queries.common_schema import response_metadata
from app.modules.requests.repositories.nginx_access_log_repository import (
    NginxAccessLogRepository,
)
from app.modules.requests.services.application_matcher import ApplicationMatcher
from app.modules.requests.services.request_path_normalizer import RequestPathNormalizer
from app.modules.requests.services.request_statistics import RequestStatistics


def log_line(**overrides) -> str:
    payload = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'remote_addr': '192.0.2.10',
        'forwarded_for': '-',
        'host': 'sentinel.example.test',
        'method': 'GET',
        'uri': '/example-app/items/123',
        'request_uri': '/example-app/items/123?token=not-exposed',
        'status': 200,
        'request_length': 128,
        'body_bytes_sent': 512,
        'request_time': 0.125,
        'upstream_connect_time': '0.010',
        'upstream_header_time': '0.020',
        'upstream_response_time': '0.100',
        'upstream_status': '200',
        'referer': '-',
        'user_agent': 'Sentinel test agent',
    }
    payload.update(overrides)
    return json.dumps(payload, ensure_ascii=False)


def event(**overrides) -> RequestEvent:
    base = RequestEvent(
        timestamp=datetime.now(timezone.utc),
        remote_addr='192.0.2.10',
        forwarded_for=None,
        host='sentinel.example.test',
        method='GET',
        uri='/example-app/items/123',
        request_uri='/example-app/items/123?secret=hidden',
        status=200,
        request_length=128,
        body_bytes_sent=512,
        request_time=0.100,
        upstream_connect_time=None,
        upstream_header_time=None,
        upstream_response_time=None,
        upstream_status=None,
        referer=None,
        user_agent='Test',
        application_id='example-app',
        application_name='Aplicação de exemplo',
        normalized_path='/example-app/items/:id',
    )
    return replace(base, **overrides)


def matcher() -> ApplicationMatcher:
    return ApplicationMatcher.from_config(
        {
            'applications': [
                {
                    'id': 'example-app',
                    'name': 'Aplicação de exemplo',
                    'enabled': True,
                    'request_matching': {
                        'path_prefixes': ['/example-app/', '/example-app/admin/']
                    },
                }
            ]
        }
    )


class NginxJsonLogParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = NginxJsonLogParser()

    def test_valid_line_is_parsed_and_typed(self) -> None:
        parsed = self.parser.parse(log_line(status='201', request_time='0.25'))
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.status, 201)
        self.assertEqual(parsed.request_time, 0.25)
        self.assertEqual(parsed.remote_addr, '192.0.2.10')
        self.assertEqual(parsed.timestamp.tzinfo, timezone.utc)

    def test_invalid_or_missing_client_ip_does_not_discard_event(self) -> None:
        ipv6 = self.parser.parse(log_line(remote_addr='2001:0db8:0:0::1'))
        invalid = self.parser.parse(log_line(remote_addr='not-an-ip'))
        missing = self.parser.parse(log_line(remote_addr=None))

        assert ipv6 is not None and invalid is not None and missing is not None
        self.assertEqual(ipv6.remote_addr, '2001:db8::1')
        self.assertIsNone(invalid.remote_addr)
        self.assertIsNone(missing.remote_addr)
        self.assertEqual(self.parser.invalid_lines, 0)

    def test_invalid_line_is_ignored_and_counted(self) -> None:
        self.assertIsNone(self.parser.parse('{not-json'))
        self.assertEqual(self.parser.invalid_lines, 1)

    def test_documented_nginx_field_names_are_accepted(self) -> None:
        parsed = self.parser.parse(log_line(timestamp='2026-10-22T10:00:00-03:00', method='GET')
                                   .replace('"timestamp"', '"time"')
                                   .replace('"method"', '"request_method"'))
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.timestamp.isoformat(), '2026-10-22T13:00:00+00:00')
        self.assertEqual(parsed.method, 'GET')

    def test_log_timestamp_without_offset_is_rejected(self) -> None:
        self.assertIsNone(self.parser.parse(log_line(timestamp='2026-10-23T11:55:01')))
        self.assertEqual(self.parser.invalid_lines, 1)

    def test_conventional_combined_log_has_no_invented_latency(self) -> None:
        parsed = self.parser.parse('192.0.2.10 - - [22/Oct/2026:10:00:00 -0300] '
                                   '"GET /example-app/items/1?secret=hidden HTTP/1.1" 200 42 "-" "agent"')
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.uri, '/example-app/items/1')
        self.assertIsNone(parsed.request_time)
        self.assertIsNone(RequestStatistics.latency((parsed,))['average_ms'])

    def test_missing_upstream_values_become_none(self) -> None:
        parsed = self.parser.parse(
            log_line(
                upstream_connect_time='-',
                upstream_header_time='',
                upstream_response_time='-',
                upstream_status='-',
            )
        )
        assert parsed is not None
        self.assertIsNone(parsed.upstream_connect_time)
        self.assertIsNone(parsed.upstream_header_time)
        self.assertIsNone(parsed.upstream_response_time)
        self.assertIsNone(parsed.upstream_status)

    def test_request_time_is_converted_to_milliseconds_for_presentation(self) -> None:
        parsed = self.parser.parse(log_line(request_time=0.321))
        assert parsed is not None
        item = RequestStatistics.recent(
            (parsed,),
            application_id=None,
            method=None,
            status=None,
            ip=None,
            path=None,
            limit=1,
        )[0]
        self.assertEqual(item['latency_ms'], 321)
        self.assertNotIn('?', item['path'])
        self.assertNotIn('request_uri', item)


class NginxConfigurationExampleTests(unittest.TestCase):
    def test_log_format_builds_valid_json_and_access_log_uses_it(self) -> None:
        config_path = Path(__file__).parents[2] / 'deploy' / 'nginx-sentinel.conf.example'
        config = config_path.read_text(encoding='utf-8')
        lines = config.splitlines()
        start = next(
            index for index, line in enumerate(lines) if line.startswith('log_format sentinel_json')
        )
        fragments = []
        for line in lines[start + 1 :]:
            fragment = line.strip()
            is_last = fragment.endswith(';')
            fragment = fragment.removesuffix(';')
            self.assertTrue(fragment.startswith("'") and fragment.endswith("'"))
            fragments.append(fragment[1:-1])
            if is_last:
                break
        template = ''.join(fragments)
        replacements = {
            '$time_iso8601': '2026-09-22T10:00:00-03:00',
            '$http_x_forwarded_for': '-',
            '$upstream_connect_time': '-',
            '$upstream_header_time': '-',
            '$upstream_response_time': '-',
            '$upstream_status': '-',
            '$http_referer': '-',
            '$http_user_agent': 'Test agent',
            '$request_method': 'GET',
            '$request_length': '100',
            '$body_bytes_sent': '200',
            '$request_time': '0.125',
            '$request_uri': '/example?value=1',
            '$remote_addr': '192.0.2.10',
            '$host': 'sentinel.example.test',
            '$status': '200',
            '$uri': '/example',
        }
        for variable, value in replacements.items():
            template = template.replace(variable, value)
        parsed = json.loads(template)
        self.assertEqual(parsed['status'], 200)
        self.assertEqual(parsed['request_time'], 0.125)
        event_from_example = NginxJsonLogParser().parse(json.dumps(parsed))
        self.assertIsNotNone(event_from_example)
        self.assertIn(
            'access_log /var/log/nginx/sentinel-access.log sentinel_json;',
            config,
        )
        for forbidden in (
            '$request_uri',
            '$http_authorization',
            '$http_cookie',
            '$http_referer',
            '$http_user_agent',
        ):
            self.assertNotIn(forbidden, config)


class ApplicationMatcherBoundaryTests(unittest.TestCase):
    def test_similar_paths_do_not_cross_match(self) -> None:
        matched = matcher()
        self.assertEqual(matched.match('/example-app/items').application_id, 'example-app')
        self.assertIsNone(matched.match('/example-application/items').application_id)


class RequestPathNormalizerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.normalizer = RequestPathNormalizer()

    def test_uuid_segment_is_normalized(self) -> None:
        path = '/processos/b8a6bb8d-52e1-5013-b6ca-a33bc8b7d328/auditoria'
        self.assertEqual(
            self.normalizer.normalize(path),
            '/processos/:id/auditoria',
        )

    def test_numeric_segment_is_normalized(self) -> None:
        self.assertEqual(self.normalizer.normalize('/usuarios/123'), '/usuarios/:id')

    def test_regular_path_is_preserved(self) -> None:
        self.assertEqual(
            self.normalizer.normalize('/usuarios/ativos/relatorio'),
            '/usuarios/ativos/relatorio',
        )


class ApplicationMatcherTests(unittest.TestCase):
    def test_path_prefix_matches_application(self) -> None:
        match = matcher().match('/example-app/items')
        self.assertEqual(match.application_id, 'example-app')

    def test_longest_prefix_wins(self) -> None:
        rules = ApplicationMatcher.from_config(
            {
                'applications': [
                    {
                        'id': 'general',
                        'name': 'Geral',
                        'request_matching': {'path_prefixes': ['/api/']},
                    },
                    {
                        'id': 'specific',
                        'name': 'Específica',
                        'request_matching': {'path_prefixes': ['/api/admin/']},
                    },
                ]
            }
        )
        self.assertEqual(rules.match('/api/admin/users').application_id, 'specific')

    def test_unmatched_path_is_identified_safely(self) -> None:
        match = matcher().match('/unknown/path')
        self.assertIsNone(match.application_id)
        self.assertEqual(match.application_name, 'Não identificado')

    def test_application_without_request_matching_remains_compatible(self) -> None:
        legacy = ApplicationMatcher.from_config(
            {
                'applications': [
                    {'id': 'legacy', 'name': 'Aplicação legada', 'enabled': True}
                ]
            }
        )
        self.assertIsNone(legacy.match('/legacy/path').application_id)


class RequestStatisticsTests(unittest.TestCase):
    def test_today_uses_sao_paulo_for_utc_and_offset_instants(self) -> None:
        now = datetime(2026, 10, 23, 3, 2, tzinfo=timezone.utc)
        events = (
            event(timestamp=datetime(2026, 10, 23, 2, 59, tzinfo=timezone.utc)),
            event(timestamp=datetime(2026, 10, 23, 0, 1, tzinfo=timezone(timedelta(hours=-3)))),
        )
        self.assertEqual(RequestStatistics.application_telemetry(events, now)['requests_today'], 1)
        with self.assertRaises(ValueError):
            RequestStatistics.application_telemetry(events, datetime(2026, 10, 23, 3, 2))
        self.assertEqual(local_day(datetime(2018, 11, 5, 2, 30, tzinfo=timezone.utc)), '2018-11-05')

    def test_percentiles_use_interpolation(self) -> None:
        values = list(range(1, 101))
        self.assertEqual(RequestStatistics.percentile(values, 0.50), 50.5)
        self.assertAlmostEqual(RequestStatistics.percentile(values, 0.90), 90.1)
        self.assertAlmostEqual(RequestStatistics.percentile(values, 0.95), 95.05)
        self.assertAlmostEqual(RequestStatistics.percentile(values, 0.99), 99.01)

    def test_status_groups_and_error_rate(self) -> None:
        now = datetime.now(timezone.utc)
        events = tuple(event(timestamp=now, status=status) for status in (200, 301, 404, 500))
        overview = RequestStatistics.overview(events, now)
        self.assertEqual(overview['status_groups'], {'2xx': 1, '3xx': 1, '4xx': 1, '5xx': 1})
        self.assertEqual(overview['error_rate_percent'], 50)

    def test_live_application_ranking_uses_utilization_definition(self) -> None:
        items = (
            event(remote_addr='8.8.8.8'),
            event(remote_addr='8.8.8.8', uri='/example-app/health'),
            event(remote_addr='8.8.8.8', application_id=None),
        )
        ranking = RequestStatistics.top_applications(items)
        self.assertEqual(len(ranking), 1)
        self.assertEqual(ranking[0]['requests'], 1)

    def test_latency_summary_contains_all_percentiles(self) -> None:
        events = tuple(event(request_time=value / 1_000) for value in (10, 20, 30, 40, 100))
        latency = RequestStatistics.latency(events)
        self.assertEqual(latency['average_ms'], 40)
        self.assertLess(latency['p95_ms'], latency['max_ms'])
        self.assertEqual(latency['max_ms'], 100)

    def test_endpoint_statistics_group_normalized_paths(self) -> None:
        items = RequestStatistics.endpoint_statistics(
            (event(uri='/users/1'), event(uri='/users/2', status=500)),
            period='24h',
            application_id=None,
            limit=10,
            sort='requests',
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['requests'], 2)
        self.assertEqual(items[0]['server_errors'], 1)

    def test_top_errors_groups_application_endpoint_and_status(self) -> None:
        errors = RequestStatistics.errors(
            (event(status=500), event(status=500), event(status=404)),
            period='24h',
            application_id=None,
            limit=10,
        )
        self.assertEqual(errors[0]['status'], 500)
        self.assertEqual(errors[0]['count'], 2)

    def test_application_telemetry_keeps_latest_timestamp_and_ip_together(self) -> None:
        local_now = datetime(
            2026,
            9,
            22,
            14,
            tzinfo=timezone(timedelta(hours=-3)),
        )
        events = (
            event(
                timestamp=datetime(2026, 9, 22, 15, 30, tzinfo=timezone.utc),
                remote_addr='192.0.2.10',
                status=404,
                request_time=0.1,
            ),
            event(
                timestamp=datetime(2026, 9, 22, 16, 50, tzinfo=timezone.utc),
                remote_addr='2001:db8::1',
                status=500,
                request_time=0.4,
            ),
            event(
                timestamp=datetime(2026, 9, 22, 16, 30, tzinfo=timezone.utc),
                remote_addr=None,
                status=200,
                request_time=0.2,
            ),
        )

        telemetry = RequestStatistics.application_telemetry(events, local_now)

        self.assertEqual(telemetry['requests_today'], 3)
        self.assertEqual(telemetry['requests_last_hour'], 2)
        self.assertEqual(telemetry['unique_ips_today'], 2)
        self.assertEqual(telemetry['status_4xx'], 1)
        self.assertEqual(telemetry['status_5xx'], 1)
        self.assertEqual(
            telemetry['last_access_at'],
            datetime(2026, 9, 22, 16, 50, tzinfo=timezone.utc),
        )
        self.assertEqual(telemetry['last_access_ip'], '2001:db8::1')


class NginxAccessLogRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = self.enterContext(tempfile.TemporaryDirectory())
        self.log_path = Path(self.temp_directory) / 'access.jsonl'

    def repository(self, *, enabled: bool = True, max_events: int = 10) -> NginxAccessLogRepository:
        return NginxAccessLogRepository(enabled, self.log_path, max_events, matcher())

    def write_lines(self, *lines: str) -> None:
        self.log_path.write_text(''.join(f'{line}\n' for line in lines), encoding='utf-8')

    def append_line(self, line: str) -> None:
        with self.log_path.open('a', encoding='utf-8') as log_file:
            log_file.write(f'{line}\n')

    def test_incremental_refresh_does_not_duplicate_lines(self) -> None:
        self.write_lines(log_line())
        repository = self.repository()
        self.assertEqual(len(repository.refresh().events), 1)
        self.assertEqual(len(repository.refresh().events), 1)

    def test_concurrent_refreshes_do_not_corrupt_cache(self) -> None:
        self.write_lines(log_line(status=200), log_line(status=201))
        repository = self.repository()
        with ThreadPoolExecutor(max_workers=8) as executor:
            snapshots = list(executor.map(lambda _: repository.refresh(), range(24)))
        self.assertTrue(all(len(snapshot.events) == 2 for snapshot in snapshots))
        self.assertEqual(len(repository.refresh().events), 2)

    def test_append_reads_only_new_events(self) -> None:
        self.write_lines(log_line(status=200))
        repository = self.repository()
        repository.refresh()
        self.append_line(log_line(status=201))
        snapshot = repository.refresh()
        self.assertEqual([item.status for item in snapshot.events], [200, 201])

    def test_truncation_reinitializes_cache(self) -> None:
        self.write_lines(log_line(status=200), log_line(status=201))
        repository = self.repository()
        repository.refresh()
        self.write_lines(log_line(status=503))
        snapshot = repository.refresh()
        self.assertEqual([item.status for item in snapshot.events], [200, 201, 503])

    def test_rotation_reopens_replaced_file(self) -> None:
        self.write_lines(log_line(status=200))
        repository = self.repository()
        repository.refresh()
        self.log_path.rename(self.log_path.with_suffix('.jsonl.1'))
        self.write_lines(log_line(status=502))
        snapshot = repository.refresh()
        self.assertEqual([item.status for item in snapshot.events], [200, 502])

    def test_malformed_line_does_not_break_repository(self) -> None:
        self.write_lines(log_line(status=200), '{invalid', log_line(status=204))
        snapshot = self.repository().refresh()
        self.assertEqual(len(snapshot.events), 2)
        self.assertEqual(snapshot.invalid_lines, 1)

    def test_max_events_is_respected_and_coverage_is_truncated(self) -> None:
        self.write_lines(*(log_line(status=200 + index) for index in range(4)))
        snapshot = self.repository(max_events=2).refresh()
        self.assertEqual(len(snapshot.events), 2)
        self.assertTrue(snapshot.truncated)

    def test_disabled_repository_has_controlled_state(self) -> None:
        snapshot = self.repository(enabled=False).refresh()
        self.assertEqual(snapshot.state, 'disabled')
        self.assertEqual(snapshot.events, ())

    def test_missing_file_has_controlled_state(self) -> None:
        snapshot = self.repository().refresh()
        self.assertEqual(snapshot.state, 'missing')
        metadata = response_metadata(snapshot)
        self.assertEqual(metadata['telemetry_status'], 'unavailable')
        self.assertFalse(metadata['source_exists'])
        self.assertFalse(metadata['source_readable'])

    def test_permission_error_has_controlled_state(self) -> None:
        self.write_lines(log_line())
        repository = self.repository()
        with patch.object(repository, '_open_log', side_effect=PermissionError):
            self.assertEqual(repository.refresh().state, 'inaccessible')


class RequestsEndpointsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.password = secrets.token_urlsafe(24)
        cls.password_hash = hash_password(cls.password)
        cls.secret_key = secrets.token_urlsafe(48)
        get_settings.cache_clear()
        from app.main import create_app

        cls.create_app = staticmethod(create_app)

    def setUp(self) -> None:
        self.temp_directory = self.enterContext(tempfile.TemporaryDirectory())
        root = Path(self.temp_directory)
        self.log_path = root / 'access.jsonl'
        self.apps_path = root / 'apps.yml'
        self.apps_path.write_text(
            'applications:\n'
            '  - id: example-app\n'
            '    name: Aplicação de exemplo\n'
            '    enabled: true\n'
            '    request_matching:\n'
            '      path_prefixes:\n'
            '        - /example-app/\n',
            encoding='utf-8',
        )
        now = datetime.now(timezone.utc)
        self.log_path.write_text(
            '\n'.join(
                [
                    log_line(timestamp=(now - timedelta(seconds=10)).isoformat(), status=200),
                    log_line(
                        timestamp=(now - timedelta(seconds=5)).isoformat(),
                        method='POST',
                        status=500,
                        uri='/example-app/items/456',
                        request_time=0.8,
                    ),
                    log_line(
                        timestamp=(now - timedelta(seconds=2)).isoformat(),
                        remote_addr='192.0.2.20',
                        status=404,
                        uri='/unmatched/123',
                    ),
                ]
            )
            + '\n',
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
            'SENTINEL_APPS_CONFIG': str(self.apps_path),
            'SENTINEL_NGINX_ENABLED': 'true',
            'SENTINEL_NGINX_ACCESS_LOG': str(self.log_path),
            'SENTINEL_NGINX_MAX_EVENTS': '100',
            'SENTINEL_STATE_DB_PATH': str(root / 'state.sqlite3'),
        }
        self.enterContext(patch.dict(os.environ, environment, clear=True))
        settings = Settings(_env_file=None)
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
        login = self.client.post(
            '/api/auth/token',
            json={'username': 'test-user', 'password': self.password},
        )
        self.headers = {'Authorization': f"Bearer {login.json()['access_token']}"}
        self.addCleanup(get_settings.cache_clear)

    def test_overview_requires_authentication(self) -> None:
        self.assertEqual(self.client.get('/api/requests/overview').status_code, 401)

    def test_recent_requires_authentication(self) -> None:
        self.assertEqual(self.client.get('/api/requests/recent').status_code, 401)

    def test_overview_returns_real_aggregates_and_coverage(self) -> None:
        response = self.client.get('/api/requests/overview', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['requests']['today'], 3)
        self.assertEqual(body['status_groups']['4xx'], 1)
        self.assertEqual(body['status_groups']['5xx'], 1)
        self.assertEqual(body['events_loaded'], 3)
        self.assertNotIn('request_uri', json.dumps(body))

    def test_recent_filters_are_applied_by_api(self) -> None:
        response = self.client.get(
            '/api/requests/recent?application_id=example-app&method=POST&status=500',
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        items = response.json()['items']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['status'], 500)
        self.assertEqual(items[0]['normalized_path'], '/example-app/items/:id')

        response = self.client.get(
            '/api/requests/recent?ip=192.0.2.20&path=unmatched',
            headers=self.headers,
        )
        self.assertEqual(len(response.json()['items']), 1)
        self.assertEqual(response.json()['items'][0]['status'], 404)

    def test_recent_limit_maximum_is_validated(self) -> None:
        response = self.client.get('/api/requests/recent?limit=101', headers=self.headers)
        self.assertEqual(response.status_code, 422)

    def test_endpoint_statistics_are_returned(self) -> None:
        response = self.client.get('/api/requests/endpoints', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        items = response.json()['items']
        self.assertTrue(items)
        self.assertIn('4xx', items[0])
        self.assertIn('5xx', items[0])

    def test_top_errors_are_grouped(self) -> None:
        response = self.client.get('/api/requests/errors', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        statuses = {item['status'] for item in response.json()['items']}
        self.assertEqual(statuses, {404, 500})

    def test_excessive_timeseries_combination_is_rejected(self) -> None:
        response = self.client.get(
            '/api/requests/timeseries?period=24h&bucket=minute',
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_timeseries_returns_ordered_buckets(self) -> None:
        response = self.client.get(
            '/api/requests/timeseries?period=1h&bucket=minute',
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        buckets = response.json()['buckets']
        self.assertEqual(len(buckets), 61)
        self.assertEqual(
            [item['timestamp'] for item in buckets],
            sorted(item['timestamp'] for item in buckets),
        )
        self.assertEqual(sum(item['requests'] for item in buckets), 3)


if __name__ == '__main__':
    unittest.main()
