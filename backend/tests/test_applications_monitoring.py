import json
import os
import secrets
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import psutil
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.modules.applications.services.application_monitoring import (
    ApplicationMonitoringService,
)
from app.modules.applications.services.application_process_metrics_sampler import (
    ApplicationProcessMetricsSampler,
    ProcessMetricsSnapshot,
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
    def __init__(
        self,
        events: tuple[RequestEvent, ...] = (),
        state: str = 'available',
    ) -> None:
        self.value = RepositorySnapshot(events, state, 0, False)  # type: ignore[arg-type]

    def refresh(self) -> RepositorySnapshot:
        return self.value


class FakeProcessMetricsSampler:
    def __init__(self, metrics: dict[int, ProcessMetricsSnapshot] | None = None) -> None:
        self.metrics = metrics or {}

    def snapshot(self) -> dict[int, ProcessMetricsSnapshot]:
        return dict(self.metrics)


def event(
    application_id: str,
    *,
    status: int = 200,
    timestamp: datetime | None = None,
    remote_addr: str | None = '192.0.2.10',
    request_time: float = 0.2,
) -> RequestEvent:
    return RequestEvent(
        timestamp=timestamp or datetime.now(timezone.utc) - timedelta(minutes=1),
        remote_addr=remote_addr,
        forwarded_for=None,
        host='example.test',
        method='GET',
        uri='/example/items/1',
        request_uri=None,
        status=status,
        request_length=10,
        body_bytes_sent=20,
        request_time=request_time,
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
        self.assertIsNone(process.cpu_percent)
        self.assertIsNone(process.memory_bytes)
        self.assertNotIn('SECRET', repr(process))


class ApplicationProcessMetricsSamplerTests(unittest.TestCase):
    class FakeProcess:
        def __init__(self, pid: int, cpu: float, memory: int, created_at: float) -> None:
            self.pid = pid
            self.cpu = cpu
            self.memory = memory
            self.created_at = created_at

        def cpu_percent(self, interval=None) -> float:
            return self.cpu

        def memory_info(self):
            return type('MemoryInfo', (), {'rss': self.memory})()

        def create_time(self) -> float:
            return self.created_at

    def test_cpu_is_primed_then_sampled_and_pid_changes_reset_metrics(self) -> None:
        runtime = FakeRuntime(
            RuntimeSnapshot(
                'pm2',
                'available',
                (ProcessSnapshot('api', 10, 'online', None, None, 10, 0, None),),
            )
        )
        processes = {
            10: self.FakeProcess(10, 7.5, 1_000, 100),
            11: self.FakeProcess(11, 2.5, 2_000, 200),
        }
        sampler = ApplicationProcessMetricsSampler(
            runtime,
            process_factory=lambda pid: processes[pid],  # type: ignore[arg-type]
        )

        sampler.collect_once()
        self.assertIsNone(sampler.snapshot()[10].cpu_percent)
        self.assertEqual(sampler.snapshot()[10].memory_bytes, 1_000)
        sampler.collect_once()
        self.assertEqual(sampler.snapshot()[10].cpu_percent, 7.5)

        runtime.value = RuntimeSnapshot(
            'pm2',
            'available',
            (ProcessSnapshot('api', 11, 'online', None, None, 0, 1, None),),
        )
        sampler.collect_once()
        self.assertNotIn(10, sampler.snapshot())
        self.assertIsNone(sampler.snapshot()[11].cpu_percent)

    def test_process_access_error_is_controlled(self) -> None:
        runtime = FakeRuntime(
            RuntimeSnapshot(
                'pm2',
                'available',
                (ProcessSnapshot('api', 10, 'online', None, None, 0, 0, None),),
            )
        )
        sampler = ApplicationProcessMetricsSampler(
            runtime,
            process_factory=lambda pid: (_ for _ in ()).throw(psutil.AccessDenied(pid)),
        )
        sampler.collect_once()
        self.assertEqual(sampler.snapshot(), {})


class ApplicationMonitoringServiceTests(unittest.TestCase):
    def test_invalid_log_format_is_unavailable_in_application_summary(self) -> None:
        snapshot = RepositorySnapshot((), 'invalid_format', 1, False)
        self.assertEqual(ApplicationMonitoringService._request_telemetry_status(snapshot), 'unavailable')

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

    def service(
        self,
        processes=(),
        events=(),
        *,
        repository_state='available',
    ) -> ApplicationMonitoringService:
        metrics = {
            process.pid: ProcessMetricsSnapshot(
                process.pid,
                process.cpu_percent,
                process.memory_bytes,
                None,
            )
            for process in processes
            if process.pid is not None and process.status == 'online'
        }
        return ApplicationMonitoringService(
            self.registry,
            FakeRuntime(RuntimeSnapshot('pm2', 'available', tuple(processes))),
            FakeProcessMetricsSampler(metrics),  # type: ignore[arg-type]
            FakeRepository(tuple(events), repository_state),  # type: ignore[arg-type]
        )

    def test_multiple_online_processes_are_aggregated(self) -> None:
        now = datetime.now(timezone.utc)
        processes = (
            ProcessSnapshot('example-api', 10, 'online', 1.5, 100, 60, 2, now),
            ProcessSnapshot('example-worker', 11, 'online', 0.5, 50, 30, 3, now),
        )
        item = self.service(processes).list_applications()[0]
        self.assertEqual(item.runtime_status, 'online')
        self.assertEqual(item.overall_status, 'partial')
        self.assertEqual(item.monitoring_coverage.state, 'partial')
        self.assertEqual(item.cpu_percent, 2)
        self.assertEqual(item.memory_bytes, 150)

    def test_missing_http_telemetry_does_not_mark_online_runtime_offline(self) -> None:
        item = self.service(
            processes=(
                ProcessSnapshot('example-api', 10, 'online', 1, 100, 60, 0, None),
                ProcessSnapshot('example-worker', 11, 'online', 0, 50, 60, 0, None),
            ),
            repository_state='missing',
        ).list_applications()[0]
        self.assertEqual(item.runtime_status, 'online')
        self.assertEqual(item.overall_status, 'partial')
        self.assertEqual(item.http_telemetry_status, 'unavailable')

    def test_missing_process_is_controlled_and_requests_are_correlated_by_id(self) -> None:
        newest = datetime.now(timezone.utc) - timedelta(seconds=10)
        detail = self.service(
            processes=(ProcessSnapshot('example-api', 10, 'online', 1, 100, 60, 0, None),),
            events=(
                event('example', timestamp=newest - timedelta(minutes=1)),
                event(
                    'example',
                    status=500,
                    timestamp=newest,
                    remote_addr='2001:db8::10',
                    request_time=0.8,
                ),
                event('other', status=500),
            ),
        ).get_application('example')
        assert detail is not None
        self.assertEqual(detail.status, 'degraded')
        self.assertEqual(detail.processes[1].status, 'not_found')
        self.assertEqual(detail.requests_today, 2)
        self.assertEqual(detail.server_errors, 1)
        self.assertEqual(detail.unique_ips_today, 2)
        self.assertEqual(detail.last_access_at, newest)
        self.assertEqual(detail.last_access_ip, '2001:db8::10')
        self.assertEqual(detail.http.last_access.timestamp, newest)
        self.assertEqual(detail.http.last_access.client_ip, '2001:db8::10')
        self.assertEqual(detail.recent_accesses[0].timestamp, newest)
        self.assertEqual(detail.recent_accesses[0].client_ip, '2001:db8::10')
        self.assertTrue(detail.sections.http_telemetry.available)
        self.assertTrue(detail.sections.runtime.available)
        self.assertEqual(detail.sections.latency.data['p95_ms'], detail.p95_ms)

    def test_active_empty_source_returns_zero_counts_without_last_access(self) -> None:
        item = self.service(events=(), repository_state='empty').list_applications()[0]

        self.assertEqual(item.request_telemetry_status, 'active')
        self.assertEqual(item.requests_today, 0)
        self.assertEqual(item.requests_last_7_days, 0)
        self.assertEqual(item.popularity_requests_last_7_days, 0)
        self.assertIsNone(item.requests_last_24_hours)
        self.assertEqual(item.requests_last_hour, 0)
        self.assertEqual(item.unique_ips_today, 0)
        self.assertIsNone(item.last_access_at)
        self.assertIsNone(item.last_access_ip)
        self.assertIsNone(item.p95_ms)
        self.assertEqual(item.reasons[0].code, 'runtime_offline')
        self.assertIn('nenhum processo', item.short_reason.lower())

    def test_missing_http_source_returns_null_metrics_instead_of_zeros(self) -> None:
        item = self.service(repository_state='missing').list_applications()[0]
        self.assertEqual(item.request_telemetry_status, 'unavailable')
        self.assertIsNone(item.requests_today)
        self.assertIsNone(item.requests_last_7_days)
        self.assertIsNone(item.unique_ips_today)
        self.assertIsNone(item.last_access_ip)
        self.assertIsNone(item.p95_ms)
        self.assertIsNone(item.error_rate_percent)
        self.assertEqual(item.reasons[-1].code, 'nginx_log_unavailable')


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
            'SENTINEL_STATE_DB_PATH': str(root / 'state.sqlite3'),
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
        self.assertEqual(response.json()['items'][0]['status'], 'unknown')
        item = response.json()['items'][0]
        self.assertIn('overall_status', item)
        self.assertIn('monitoring_coverage', item)
        self.assertEqual(item['runtime_status'], 'not_detected')
        detail = self.client.get('/api/applications/example', headers=self.headers)
        self.assertEqual(detail.status_code, 200)
        self.assertIn('http', detail.json())
        self.assertIn('recent_accesses', detail.json())
        self.assertIn('slowest_endpoints', detail.json())
        self.assertEqual(set(detail.json()['sections']), {
            'summary', 'availability', 'runtime', 'http_telemetry', 'latency',
            'endpoints', 'errors', 'recent_accesses',
        })
        self.assertIn('4xx', detail.json())
        history = self.client.get('/api/overview/history', headers=self.headers)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()['retention_days'], 365)
        self.assertEqual(history.json()['utilization_requested_period_days'], 30)
        self.assertEqual(history.json()['utilization_period_days'], 0)
        self.assertIn('most_used', history.json()['utilization_ranking'])
        self.assertIn('coverage_ratio', history.json()['utilization_coverage'])
        selected_history = self.client.get('/api/overview/history?period_days=7&sort_by=days',
                                           headers=self.headers)
        self.assertEqual(selected_history.status_code, 200, selected_history.json())
        self.assertEqual(selected_history.json()['utilization_requested_period_days'], 7)
        self.assertEqual(selected_history.json()['utilization_period_days'], 0)
        self.assertEqual(self.client.get('/api/overview/history?period_days=2',
                                         headers=self.headers).status_code, 422)
        self.assertIn('least_used_applications', history.json())
        self.assertTrue(history.json()['requests_coverage']['partial'])
        self.assertIn('period_start_local', history.json()['requests_coverage'])
        self.assertEqual(set(history.json()['requests_coverage_by_period']), {'today', '7d', '30d'})
        missing = self.client.get('/api/applications/missing', headers=self.headers)
        self.assertEqual(missing.status_code, 404)


if __name__ == '__main__':
    unittest.main()
