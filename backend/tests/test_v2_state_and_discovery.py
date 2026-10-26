import json
import hashlib
import os
import secrets
import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.agent import destination_url
from app.core.state_store import StateStore
from app.core.config import get_settings
from app.core.security import hash_password
from app.modules.applications.services.nginx_discovery import (
    NginxDiscovery, NginxDiscoverySnapshot, NginxRoute,
)
from app.modules.applications.services.discovered_application_registry import DiscoveredApplicationRegistry
from app.modules.applications.services.availability_sampler import AvailabilitySampler
from app.modules.applications.entities.application import ApplicationDefinition, RuntimeDefinition
from app.modules.applications.services.runtime.process_runtime import ProcessSnapshot, RuntimeSnapshot
from app.modules.applications.services.runtime.discovered_runtime import CommandRuntime
from app.modules.requests.repositories.nginx_access_log_repository import (
    MultiNginxAccessLogRepository, NginxAccessLogRepository,
)
from app.modules.requests.services.application_matcher import ApplicationMatcher
from tests.test_requests_monitoring import event, log_line, matcher


class DurableNginxTests(unittest.TestCase):
    def setUp(self):
        self.directory = self.enterContext(TemporaryDirectory())
        self.log = Path(self.directory) / 'access.log'
        self.store = StateStore(Path(self.directory) / 'state.sqlite3')

    def repository(self):
        return NginxAccessLogRepository(True, self.log, 100, matcher(), state_store=self.store)

    def test_daily_telemetry_coverage_distinguishes_partial_and_unobserved_days(self):
        now = datetime(2026, 10, 26, 12, 0, tzinfo=timezone.utc)
        prior_day_start = datetime(2026, 10, 25, 3, 0, tzinfo=timezone.utc)
        with self.store._connect() as connection:
            connection.executemany(
                'INSERT INTO telemetry_observation(source_set, bucket) VALUES (?, ?)',
                [('nginx-test', (prior_day_start + timedelta(minutes=5 * index)).isoformat())
                 for index in range(288)],
            )
        self.store.record_telemetry_observation(now, 'nginx-test')
        coverage = self.store.daily_telemetry_coverage(3, source_set='nginx-test', now=now)
        self.assertEqual(coverage['2026-10-26']['state'], 'partial')
        self.assertLess(coverage['2026-10-26']['coverage_ratio'], 0.95)
        self.assertEqual(coverage['2026-10-25']['state'], 'complete')
        self.assertEqual(coverage['2026-10-24']['state'], 'none')

    def write(self, path='/example-app/items/1', ip='8.8.8.8'):
        with self.log.open('a', encoding='utf-8') as stream:
            stream.write(log_line(uri=path, remote_addr=ip) + '\n')

    def test_checkpoint_prevents_duplicate_after_restart(self):
        self.write()
        self.repository().refresh()
        self.assertEqual(self.store.daily('example-app')[-1]['raw_requests'], 1)
        self.repository().refresh()
        self.assertEqual(self.store.daily('example-app')[-1]['raw_requests'], 1)
        self.write('/example-app/health')
        self.repository().refresh()
        daily = self.store.daily('example-app')[-1]
        self.assertEqual(daily['raw_requests'], 2)
        self.assertEqual(daily['popularity_requests'], 1)

    def test_checkpoint_contains_only_digest_and_survives_restart(self):
        self.write('/example-app/secret-path')
        self.repository().refresh()
        with closing(sqlite3.connect(self.store.path)) as connection:
            marker, size = connection.execute('SELECT marker, marker_size FROM log_checkpoints').fetchone()
        self.assertEqual(len(marker), 32)
        self.assertGreater(size, 0)
        self.assertNotIn(b'secret-path', marker)
        self.repository().refresh()
        self.assertEqual(self.store.daily('example-app')[-1]['raw_requests'], 1)

    def test_legacy_raw_checkpoint_is_hashed_by_migration(self):
        self.write('/example-app/secret-path')
        self.repository().refresh()
        raw = b'GET /example-app/secret-path'
        with closing(sqlite3.connect(self.store.path)) as connection, connection:
            path, device, inode, offset, updated_at = connection.execute(
                'SELECT path, device, inode, offset, updated_at FROM log_checkpoints'
            ).fetchone()
            connection.execute('DROP TABLE log_checkpoints')
            connection.execute('''CREATE TABLE log_checkpoints (
                path TEXT PRIMARY KEY, device INTEGER NOT NULL, inode INTEGER NOT NULL,
                offset INTEGER NOT NULL, marker BLOB NOT NULL, updated_at TEXT NOT NULL)''')
            connection.execute('INSERT INTO log_checkpoints VALUES (?, ?, ?, ?, ?, ?)',
                               (path, device, inode, offset, raw, updated_at))
            connection.execute('DELETE FROM schema_migrations WHERE version=3')
        StateStore(self.store.path)
        with closing(sqlite3.connect(self.store.path)) as connection:
            marker, size = connection.execute('SELECT marker, marker_size FROM log_checkpoints').fetchone()
        self.assertEqual(marker, hashlib.sha256(raw).digest())
        self.assertEqual(size, len(raw))

    def test_rename_rotation_reads_old_tail_and_new_file_once(self):
        self.write()
        reader = self.repository()
        reader.refresh()
        self.write('/example-app/late')
        self.log.rename(self.log.with_suffix('.log.1'))
        self.write('/example-app/new')
        reader.refresh()
        self.assertEqual(self.store.daily('example-app')[-1]['raw_requests'], 3)
        self.repository().refresh()
        self.assertEqual(self.store.daily('example-app')[-1]['raw_requests'], 3)

    def test_restart_after_rotation_catches_up_rotated_file(self):
        self.write()
        self.repository().refresh()
        self.write('/example-app/late')
        self.log.rename(self.log.with_suffix('.log.1'))
        self.write('/example-app/new')
        self.repository().refresh()
        self.assertEqual(self.store.daily('example-app')[-1]['raw_requests'], 3)

    def test_missing_log_is_distinct_from_zero(self):
        self.assertEqual(self.repository().refresh().state, 'missing')

    def test_invalid_format_and_unmatched_events_have_specific_diagnostics(self):
        self.log.write_text('not an HTTP access log\n', encoding='utf-8')
        invalid = self.repository().refresh()
        self.assertEqual(invalid.state, 'invalid_format')
        self.assertEqual(invalid.source_diagnostics[0]['rejected_events'], 1)
        self.log.write_text(log_line(uri='/another-app/item') + '\n', encoding='utf-8')
        unmatched = self.repository().refresh()
        self.assertEqual(unmatched.source_diagnostics[0]['state'], 'correlation_unavailable')
        self.assertEqual(unmatched.source_diagnostics[0]['uncorrelated_events'], 1)

    def test_multiple_logs_report_partial_coverage(self):
        self.write()
        missing = NginxAccessLogRepository(
            True, Path(self.directory) / 'missing.log', 100, matcher(), state_store=self.store,
        )
        combined = MultiNginxAccessLogRepository([self.repository(), missing], 100)
        value = combined.refresh()
        self.assertEqual(value.state, 'partial')
        self.assertEqual(len(value.events), 1)
        self.assertTrue(value.truncated)

    def test_remote_snapshot_is_durable_and_replay_cannot_rewind(self):
        host_id = 'remote-1'
        safe = {'observed_at': '2026-10-22T12:00:00+00:00',
                'system': {'cpu_percent': 8},
                'applications': [{'id': 'app', 'requests_today': 20,
                                  'last_access_ip': '8.8.8.8', 'url': '/secret'}],
                'mysql': {'status': 'online', 'query': 'SELECT secret'},
                'recent_accesses': [{'ip': '8.8.8.8'}]}
        self.store.put_remote_host(host_id, 'new', '2026-10-22T12:00:00+00:00', safe)
        self.store.put_remote_host(host_id, 'old', '2026-10-22T11:00:00+00:00', safe)
        persisted = StateStore(self.store.path).remote_hosts()[0]['payload']
        serialized = json.dumps(persisted)
        self.assertEqual(persisted['applications'][0]['requests_today'], 20)
        self.assertNotIn('8.8.8.8', serialized)
        self.assertNotIn('/secret', serialized)
        self.assertNotIn('SELECT', serialized)

    def test_hourly_and_daily_aggregates_and_host_metrics_survive_restart(self):
        self.write()
        self.repository().refresh()
        self.store.record_metric('host', {'cpu_percent': 42}, datetime.now(timezone.utc))
        reopened = StateStore(self.store.path)
        connection = sqlite3.connect(self.store.path)
        try:
            hourly = connection.execute('SELECT SUM(raw_requests) FROM hourly_traffic').fetchone()[0]
        finally:
            connection.close()
        self.assertEqual(hourly, 1)
        self.assertEqual(reopened.metric_history('host', 'cpu_percent')[-1]['average'], 42)

    def test_local_day_rollover_uses_sao_paulo_and_survives_restart(self):
        before = event(timestamp=datetime(2026, 10, 23, 2, 59, tzinfo=timezone.utc))
        after = event(timestamp=datetime(2026, 10, 23, 3, 1, tzinfo=timezone.utc))
        self.store.ingest_log(self.log, 1, 1, 2, b'xx', [before, after])
        with patch('app.core.state_store.reporting_today', return_value='2026-10-23'):
            rows = StateStore(self.store.path).daily('example-app', 2)
            totals = StateStore(self.store.path).daily_totals(2)
            coverage = StateStore(self.store.path).traffic_coverage_periods({'example-app'})
        self.assertEqual([row['day'] for row in rows], ['2026-10-22', '2026-10-23'])
        self.assertEqual([row['raw_requests'] for row in rows], [1, 1])
        self.assertEqual(sum(row['raw_requests'] for row in totals), 2)
        self.assertEqual(coverage['today']['first_observed_hour'], '2026-10-23T03:00:00+00:00')
        self.assertEqual(coverage['7d']['first_observed_hour'], '2026-10-23T02:00:00+00:00')
        self.assertTrue(coverage['30d']['partial'])

    def test_hourly_migration_backfills_local_day_without_changing_counts(self):
        legacy = Path(self.directory) / 'hourly-v3.sqlite3'
        with closing(sqlite3.connect(legacy)) as connection, connection:
            connection.execute('CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)')
            for version, statements in enumerate(StateStore.MIGRATIONS[:3], start=1):
                for statement in statements:
                    connection.execute(statement)
                connection.execute('INSERT INTO schema_migrations VALUES (?, ?)', (version, '2026-10-23'))
            connection.execute('''INSERT INTO hourly_traffic(application_id, hour, raw_requests,
                popularity_requests, last_access_at) VALUES (?, ?, ?, ?, ?)''',
                ('example-app', '2026-10-23T02:00:00+00:00', 4, 3,
                 '2026-10-23T02:30:00+00:00'))
        StateStore(legacy)
        with closing(sqlite3.connect(legacy)) as connection:
            row = connection.execute('SELECT local_day, raw_requests, popularity_requests FROM hourly_traffic').fetchone()
        self.assertEqual(row, ('2026-10-22', 4, 3))

    def test_uncorrelated_events_do_not_inflate_application_aggregates(self):
        events = [event(), event(application_id=None, application_name='Sem aplicação'),
                  event(application_id='removed-app')]
        self.store.ingest_log(self.log, 1, 1, 2, b'xx', events)
        self.assertEqual(self.store.daily_totals(1)[0]['raw_requests'], 2)
        self.assertEqual(self.store.daily_totals(1, {'example-app'})[0]['raw_requests'], 1)
        self.assertEqual({row['application_id'] for row in self.store.application_totals(1)},
                         {'example-app', 'removed-app'})
        self.assertIsNone(self.store.last_access(''))

    def test_unknown_breaks_incident_continuity_and_online_closes_confirmed_outage(self):
        app = 'availability-test'
        self.store.record_availability(app, 'online')
        self.store.record_availability(app, 'offline')
        self.store.record_availability(app, 'unknown')
        self.store.record_availability(app, 'online')
        incident = self.store.incidents()[0]
        self.assertIsNone(incident['duration_seconds'])
        self.store.record_availability(app, 'offline')
        self.store.record_availability(app, 'online')
        self.assertIsNotNone(self.store.incidents()[0]['duration_seconds'])

    def test_first_offline_observation_does_not_invent_outage_start(self):
        self.store.record_availability('never-seen', 'offline')
        self.assertEqual(self.store.incidents(), [])

    def test_availability_sampler_requires_consecutive_offline_checks(self):
        app = ApplicationDefinition('stable-app', 'Stable', RuntimeDefinition('pm2', ('stable',)))
        registry = type('Registry', (), {'list': lambda self: (app,)})()
        class Runtime:
            status = 'online'
            def snapshot(self):
                return RuntimeSnapshot('pm2', 'available', (ProcessSnapshot(
                    'stable', 1, self.status, None, None, None, 0, None, 'pm2'
                ),), {'pm2': 'available'})
        runtime = Runtime()
        sampler = AvailabilitySampler(registry, runtime, self.store, 15, failure_threshold=2)
        sampler.sample_once()
        runtime.status = 'offline'
        sampler.sample_once()
        self.assertEqual(self.store.incidents(), [])
        sampler.sample_once()
        self.assertEqual(len(self.store.incidents()), 1)

    def test_backup_is_consistent_and_reopenable(self):
        self.write()
        self.repository().refresh()
        backup = self.store.backup_to(Path(self.directory) / 'backup.sqlite3')
        reopened = StateStore(backup)
        self.assertEqual(reopened.daily('example-app')[-1]['raw_requests'], 1)
        with closing(sqlite3.connect(self.store.path)) as connection:
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def test_legacy_remote_payload_migration_purges_sensitive_fields(self):
        legacy = Path(self.directory) / 'legacy.sqlite3'
        connection = sqlite3.connect(legacy)
        try:
            connection.executescript('''
                CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE log_checkpoints(path TEXT PRIMARY KEY, device INTEGER NOT NULL, inode INTEGER NOT NULL,
                    offset INTEGER NOT NULL, marker BLOB NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE daily_traffic(application_id TEXT NOT NULL, day TEXT NOT NULL,
                    raw_requests INTEGER NOT NULL DEFAULT 0, popularity_requests INTEGER NOT NULL DEFAULT 0,
                    http_4xx INTEGER NOT NULL DEFAULT 0, http_5xx INTEGER NOT NULL DEFAULT 0,
                    latency_total_ms REAL NOT NULL DEFAULT 0, latency_count INTEGER NOT NULL DEFAULT 0,
                    last_access_at TEXT, PRIMARY KEY(application_id, day));
                CREATE TABLE availability_events(id INTEGER PRIMARY KEY, application_id TEXT NOT NULL,
                    status TEXT NOT NULL, observed_at TEXT NOT NULL);
                CREATE INDEX availability_application_time ON availability_events(application_id, observed_at DESC);
                CREATE TABLE remote_hosts(host_id TEXT PRIMARY KEY, hostname TEXT NOT NULL,
                    observed_at TEXT NOT NULL, received_at TEXT NOT NULL, payload TEXT NOT NULL);
                INSERT INTO remote_hosts VALUES ('h', 'host', '2026-10-22T12:00:00+00:00',
                    '2026-10-22T12:00:00+00:00', '{"system":{"cpu_percent":2},"recent_accesses":[{"ip":"8.8.8.8"}]}');
            ''')
            connection.commit()
        finally:
            connection.close()
        upgraded = StateStore(legacy)
        serialized = json.dumps(upgraded.remote_hosts())
        self.assertNotIn('8.8.8.8', serialized)
        self.assertIn('cpu_percent', serialized)

    def test_sqlite_failure_retries_from_durable_checkpoint(self):
        reader = self.repository()
        self.write()
        with patch.object(self.store, 'ingest_log', side_effect=sqlite3.OperationalError('full')):
            self.assertEqual(reader.refresh().state, 'storage_error')
        self.assertEqual(reader.refresh().state, 'available')
        self.assertEqual(self.store.daily('example-app')[-1]['raw_requests'], 1)


class DiscoveryTests(unittest.TestCase):
    def test_pm2_cluster_instances_share_one_application(self):
        runtime = type('Runtime', (), {'snapshot': lambda self: RuntimeSnapshot(
            'pm2', 'available', (
                ProcessSnapshot('orders-api', 11, 'online', None, None, None, 0, None, 'pm2', (3000,)),
                ProcessSnapshot('orders-api', 12, 'online', None, None, None, 0, None, 'pm2', (3000,)),
            ), {'pm2': 'available'})})()
        nginx = type('Nginx', (), {'snapshot': lambda self: NginxDiscoverySnapshot(
            'available', (NginxRoute('orders.example.test', '/api/', 'http://127.0.0.1:3000', 3000),), ()
        )})()
        apps = DiscoveredApplicationRegistry(runtime, nginx, {'applications': []}).list()
        self.assertEqual(len([app for app in apps if app.type == 'application']), 1)
        self.assertEqual(apps[0].runtime.process_names, ('orders-api',))

    def test_server_level_root_discovers_static_site(self):
        routes, _ = NginxDiscovery.parse('server { server_name static.example.test; root /srv/site; }')
        self.assertEqual((routes[0].domain, routes[0].path, routes[0].static),
                         ('static.example.test', '/', True))

    def test_domain_name_alone_does_not_confirm_runtime_correlation(self):
        runtime = type('Runtime', (), {'snapshot': lambda self: RuntimeSnapshot(
            'pm2', 'available', (ProcessSnapshot(
                'orders', 123, 'online', None, None, None, 0, None, 'pm2'
            ),), {'pm2': 'available'})})()
        nginx = type('Nginx', (), {'snapshot': lambda self: NginxDiscoverySnapshot(
            'available', (NginxRoute('orders.example.test', '/', None, None),), ()
        )})()
        app = DiscoveredApplicationRegistry(runtime, nginx, {'applications': []}).list()[0]
        self.assertEqual(app.correlation_state, 'partial')
        self.assertLess(app.correlation_confidence, 0.85)

    def test_regex_location_maps_to_known_upstream_without_becoming_an_app(self):
        runtime = type('Runtime', (), {'snapshot': lambda self: RuntimeSnapshot(
            'pm2', 'available', (ProcessSnapshot(
                'orders-api', 123, 'online', None, None, None, 0, None, 'pm2', (3000,)
            ),), {'pm2': 'available'})})()
        nginx = type('Nginx', (), {'snapshot': lambda self: NginxDiscoverySnapshot(
            'available', (NginxRoute('orders.example.test', r'^/api/v[0-9]+/',
                                     'http://127.0.0.1:3000', 3000, 'regex', 'technical_pattern'),), ()
        )})()
        registry = DiscoveredApplicationRegistry(runtime, nginx, {'applications': []})
        self.assertEqual(registry.match('/api/v1/items', 'orders.example.test').application_id,
                         'auto:orders-api')
        self.assertEqual(len([item for item in registry.list() if item.type == 'application']), 1)

    def test_only_active_includes_supply_routes_and_conventional_logs(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'sites-enabled').mkdir()
            (root / 'sites-available').mkdir()
            (root / 'nginx.conf').write_text('http { include sites-enabled/*; }', encoding='utf-8')
            (root / 'sites-enabled' / 'live').write_text(
                'server { server_name live.example.test; '
                'access_log /var/log/nginx/live.log combined; '
                'location / { proxy_pass http://127.0.0.1:3000; } }', encoding='utf-8')
            (root / 'sites-available' / 'unused.conf').write_text(
                'server { server_name unused.example.test; '
                'access_log /var/log/nginx/unused.log combined; '
                'location / { proxy_pass http://127.0.0.1:3001; } }', encoding='utf-8')
            snapshot = NginxDiscovery(root).snapshot()
            self.assertEqual([route.domain for route in snapshot.routes], ['live.example.test'])
            self.assertEqual(snapshot.access_logs, (Path('/var/log/nginx/live.log'),))

    def test_nginx_domain_route_and_port(self):
        routes, logs = NginxDiscovery.parse('''
            server { server_name app.example.test;
              location /api/ { proxy_pass http://127.0.0.1:3000; }
              access_log /var/log/nginx/sentinel.log sentinel_json;
            }
        ''')
        self.assertEqual((routes[0].domain, routes[0].path, routes[0].port),
                         ('app.example.test', '/api/', 3000))
        self.assertIn(Path('/var/log/nginx/sentinel.log'), logs)

    def test_docker_discovery_does_not_require_socket_privileges(self):
        runtime = CommandRuntime('docker', [])
        value = runtime._parse(json.dumps({
            'Names': 'api', 'State': 'running', 'Ports': '0.0.0.0:3000->3000/tcp'
        }))
        self.assertEqual(value.processes[0].name, 'api')
        self.assertEqual(value.processes[0].ports, (3000,))
        remapped = runtime._parse(json.dumps({
            'Names': 'api', 'State': 'running', 'Ports': '0.0.0.0:8080->3000/tcp'
        }))
        self.assertEqual(remapped.processes[0].ports, (3000, 8080))

    def test_systemd_ignores_inactive_units_and_requires_application_evidence(self):
        runtime = CommandRuntime('systemd', [])
        parsed = runtime._parse('''
  cron.service loaded active running Regular background program processing daemon
  legacy.service loaded inactive dead Old service
  custom-api.service loaded active running Custom API
''')
        self.assertEqual([item.name for item in parsed.processes], ['cron', 'custom-api'])
        self.assertFalse(parsed.processes[0].application_candidate)
        self.assertFalse(parsed.processes[1].application_candidate)

    def test_static_publication_root_is_application_not_asset_noise(self):
        routes, _ = NginxDiscovery.parse('''
            server { server_name docs.example.test;
              location / { root /srv/www/docs; }
              location /assets/ { alias /srv/www/docs/assets/; }
            }
        ''')
        self.assertEqual(routes[0].classification, 'application')
        self.assertTrue(routes[0].static)
        self.assertEqual(routes[1].classification, 'static_pattern')

    def test_agent_requires_https(self):
        with self.assertRaises(ValueError):
            destination_url('http://central.example.test')
        self.assertEqual(destination_url('https://central.example.test'),
                         'https://central.example.test/api/agent/snapshots')

    def test_port_correlation_merges_route_and_process(self):
        runtime = type('Runtime', (), {'snapshot': lambda self: RuntimeSnapshot(
            'mixed', 'available', (
                ProcessSnapshot('web-api', 123, 'online', None, None, None, 0, None,
                                'pm2', (3000,)),
                ProcessSnapshot('custom-api', 124, 'online', None, None, None, 0, None,
                                'systemd', (3000,), False, ()),
                ProcessSnapshot('sshd', 456, 'online', None, None, None, 0, None,
                                'systemd'),
            ), {'pm2': 'available', 'systemd': 'available'},
        )})()
        nginx = type('Nginx', (), {'snapshot': lambda self: NginxDiscoverySnapshot(
            'available', (NginxRoute('web.example.test', '/', 'http://127.0.0.1:3000', 3000),), ()
        )})()
        registry = DiscoveredApplicationRegistry(runtime, nginx, {'applications': []})
        applications = registry.list()
        self.assertEqual(len(applications), 1)
        self.assertEqual(applications[0].routes, ('/',))
        self.assertEqual(applications[0].type, 'application')
        self.assertEqual(applications[0].runtime.type, 'mixed')
        self.assertEqual(set(applications[0].runtime.process_names), {'web-api', 'custom-api'})
        self.assertEqual(applications[0].correlation_state, 'fully_correlated')
        self.assertGreaterEqual(applications[0].correlation_confidence, 0.98)
        self.assertEqual(registry.match('/', 'web.example.test').application_id,
                         applications[0].id)

    def test_route_patterns_are_not_promoted_to_application(self):
        routes, _ = NginxDiscovery.parse('''
            server { server_name example.test;
              location ~* \\.(css|js|png)$ { root /srv/www; }
              location ~ ^/api/(v[0-9]+)/ { proxy_pass http://127.0.0.1:8080; }
            }
        ''')
        self.assertEqual(routes[0].classification, 'static_pattern')
        self.assertEqual(routes[0].match_mode, 'regex_ci')
        self.assertEqual(routes[1].classification, 'technical_pattern')
        self.assertEqual(routes[1].match_mode, 'regex')

    def test_literal_route_without_runtime_is_orphan_and_explained(self):
        nginx = type('Nginx', (), {'snapshot': lambda self: NginxDiscoverySnapshot(
            'available', (NginxRoute('orphan.example.test', '/v1/', None, None),), ()
        )})()
        runtime = type('Runtime', (), {'snapshot': lambda self: RuntimeSnapshot('mixed', 'available', (), {})})()
        app = DiscoveredApplicationRegistry(runtime, nginx, {'applications': []}).list()[0]
        self.assertEqual(app.type, 'orphan_route')
        self.assertEqual(app.correlation_state, 'route_only')


class AgentEndpointTests(unittest.TestCase):
    def test_ingest_requires_agent_token_and_hosts_require_jwt(self):
        from app.main import create_app

        password = secrets.token_urlsafe(24)
        token = secrets.token_urlsafe(48)
        with TemporaryDirectory() as directory:
            environment = {
                'SENTINEL_NODE_NAME': 'central', 'SENTINEL_ENVIRONMENT': 'test',
                'SENTINEL_USERNAME': 'tester',
                'SENTINEL_PASSWORD_HASH': hash_password(password),
                'SENTINEL_SECRET_KEY': secrets.token_urlsafe(48),
                'SENTINEL_AGENT_TOKENS': json.dumps({'agent-1': token}),
                'SENTINEL_STATE_DB_PATH': str(Path(directory) / 'state.sqlite3'),
                'SENTINEL_ALLOWED_CLIENT_IPS': '127.0.0.1',
                'SENTINEL_ALLOWED_HOSTS': 'localhost',
                'SENTINEL_MYSQL_ENABLED': 'false',
                'SENTINEL_NGINX_ENABLED': 'false',
            }
            with patch.dict(os.environ, environment):
                get_settings.cache_clear()
                try:
                    with TestClient(create_app(), base_url='http://localhost',
                                    client=('127.0.0.1', 12345)) as client:
                        payload = {'host_id': 'agent-1', 'hostname': 'remote',
                                   'observed_at': datetime.now(timezone.utc).isoformat(),
                                   'system': {'cpu_percent': 5}, 'applications': []}
                        self.assertEqual(client.post('/api/agent/snapshots', json=payload).status_code, 401)
                        self.assertEqual(client.post('/api/agent/snapshots', json=payload,
                                         headers={'Authorization': f'Bearer {token}'}).status_code, 204)
                        self.assertEqual(client.post('/api/agent/snapshots', json={**payload, 'host_id': 'agent-2'},
                                         headers={'Authorization': f'Bearer {token}'}).status_code, 401)
                        self.assertEqual(client.get('/api/hosts').status_code, 401)
                        login = client.post('/api/auth/token', json={
                            'username': 'tester', 'password': password,
                        })
                        headers = {'Authorization': f"Bearer {login.json()['access_token']}"}
                        hosts = client.get('/api/hosts', headers=headers)
                        self.assertEqual(hosts.status_code, 200)
                        self.assertIn('agent-1', [item['id'] for item in hosts.json()['items']])
                        self.assertEqual(client.get('/api/overview', headers=headers).status_code, 200)
                        self.assertEqual(client.get('/api/diagnostics/collectors', headers=headers).status_code, 200)
                        self.assertEqual(client.get('/api/applications/ranking', headers=headers).status_code, 200)
                        mysql = client.get('/api/database/overview', headers=headers)
                        self.assertEqual(mysql.status_code, 200)
                        self.assertEqual(mysql.json()['status'], 'disabled')
                        self.assertEqual(client.get('/api/database/query-digests', headers=headers).status_code, 200)
                        self.assertEqual(client.get('/api/database/schemas', headers=headers).status_code, 404)
                finally:
                    get_settings.cache_clear()


if __name__ == '__main__':
    unittest.main()
