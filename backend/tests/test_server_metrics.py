import asyncio
import os
import secrets
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import psutil
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.modules.server.collectors.system_metrics_collector import (
    SystemMetricsCollector,
)
from app.modules.server.collectors.filesystem_collector import FilesystemCollector
from app.modules.server.queries.get_server_overview.get_server_overview_query import (
    GetServerOverviewQuery,
)
from app.modules.server.services.system_metrics_sampler import SystemMetricsSampler
from app.modules.server.services.top_processes_sampler import TopProcessesSampler
from app.shared.cqrs.error_code import ErrorCode


def wait_for_snapshot(sampler: SystemMetricsSampler, timeout_seconds: float = 1.0):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        snapshot = sampler.get_snapshot()
        if snapshot is not None:
            return snapshot
        time.sleep(0.005)
    raise AssertionError('O sampler não produziu um snapshot no prazo esperado.')


class SystemMetricsSamplerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = Settings(
            _env_file=None,
            node_name='test-node',
            environment='test',
            username='test-user',
            password_hash='hash',
            secret_key='x' * 32,
        )
        self.collector = SystemMetricsCollector(self.settings)

    def start_sampler(self, interval: float = 0.02) -> SystemMetricsSampler:
        sampler = SystemMetricsSampler(self.collector, interval_seconds=interval)
        sampler.start()
        self.addCleanup(sampler.stop)
        return sampler

    def test_sampler_produces_valid_timestamped_snapshot(self) -> None:
        snapshot = wait_for_snapshot(self.start_sampler())
        self.assertIsNotNone(snapshot.sampled_at.tzinfo)
        self.assertGreater(snapshot.sample_interval_seconds or 0, 0)
        self.assertGreaterEqual(snapshot.cpu.percent, 0)
        self.assertLessEqual(snapshot.cpu.percent, 100)
        for core in snapshot.cpu.cores:
            self.assertGreaterEqual(core.percent, 0)
            self.assertLessEqual(core.percent, 100)
        if snapshot.cpu.logical_cores is not None:
            self.assertEqual(len(snapshot.cpu.cores), snapshot.cpu.logical_cores)

    def test_sampler_updates_snapshot_after_interval(self) -> None:
        sampler = self.start_sampler()
        first = wait_for_snapshot(sampler)
        deadline = time.monotonic() + 0.5
        while sampler.get_snapshot() is first and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertIsNot(sampler.get_snapshot(), first)

    def test_isolated_collection_error_does_not_stop_sampler(self) -> None:
        original_collect = self.collector.collect_overview
        attempts = 0

        def flaky_collect(*args, **kwargs):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise OSError('falha transitória')
            return original_collect(*args, **kwargs)

        with patch.object(self.collector, 'collect_overview', side_effect=flaky_collect):
            sampler = self.start_sampler()
            snapshot = wait_for_snapshot(sampler)
        self.assertGreaterEqual(attempts, 2)
        self.assertIsNotNone(snapshot)
        self.assertTrue(sampler.is_running)

    def test_shutdown_stops_sampler(self) -> None:
        sampler = self.start_sampler()
        wait_for_snapshot(sampler)
        sampler.stop()
        self.assertFalse(sampler.is_running)

    def test_network_rates_start_null_and_never_become_negative(self) -> None:
        sampler = self.start_sampler(interval=0.1)
        first = wait_for_snapshot(sampler)
        self.assertIsNone(first.network.upload_bytes_per_second)
        self.assertIsNone(first.network.download_bytes_per_second)
        deadline = time.monotonic() + 0.5
        second = first
        while second is first and time.monotonic() < deadline:
            time.sleep(0.005)
            second = sampler.get_snapshot() or first
        self.assertIsNotNone(second.network.upload_bytes_per_second)
        self.assertIsNotNone(second.network.download_bytes_per_second)
        self.assertGreaterEqual(second.network.upload_bytes_per_second or 0, 0)
        self.assertGreaterEqual(second.network.download_bytes_per_second or 0, 0)
        self.assertIsNone(self.collector._network_rate(1, 2, 1))

    def test_query_reports_snapshot_as_temporarily_unavailable_before_first_sample(
        self,
    ) -> None:
        sampler = SystemMetricsSampler(self.collector, interval_seconds=1)
        result = asyncio.run(GetServerOverviewQuery(sampler).execute())
        self.assertEqual(result.error_code, ErrorCode.TEMPORARILY_UNAVAILABLE)

    def test_memory_values_are_coherent(self) -> None:
        memory = wait_for_snapshot(self.start_sampler()).memory
        self.assertGreater(memory.total_bytes, 0)
        self.assertLessEqual(memory.used_bytes, memory.total_bytes)
        self.assertLessEqual(memory.available_bytes, memory.total_bytes)
        self.assertGreaterEqual(memory.percent, 0)
        self.assertLessEqual(memory.percent, 100)

    def test_platform_metadata_is_portable(self) -> None:
        self.collector.prime_cpu()
        for platform_name in ('Windows', 'Linux'):
            with self.subTest(platform=platform_name), patch(
                'app.modules.server.collectors.system_metrics_collector.platform.system',
                return_value=platform_name,
            ):
                snapshot = self.collector.collect_overview(sample_interval_seconds=0.01)
                self.assertEqual(snapshot.platform, platform_name)

    def test_unavailable_load_average_is_optional(self) -> None:
        self.collector.prime_cpu()
        with patch.object(psutil, 'getloadavg', side_effect=OSError):
            snapshot = self.collector.collect_overview(sample_interval_seconds=0.01)
        self.assertIsNone(snapshot.load)

    def test_disk_io_rates_use_counter_delta(self) -> None:
        previous = SimpleNamespace(
            read_bytes_total=1_000,
            write_bytes_total=2_000,
            read_count=10,
            write_count=20,
        )
        counters = SimpleNamespace(
            read_bytes=1_500,
            write_bytes=2_800,
            read_count=14,
            write_count=26,
            read_time=12,
            write_time=18,
        )
        values = self.collector._disk_counter_values(counters, previous, 2)
        self.assertEqual(values['read_bytes_per_second'], 250)
        self.assertEqual(values['write_bytes_per_second'], 400)
        self.assertEqual(values['reads_per_second'], 2)
        self.assertEqual(values['writes_per_second'], 3)

    def test_reset_disk_counter_does_not_create_negative_rate(self) -> None:
        self.assertIsNone(self.collector._counter_rate(10, 20, 1))

    def test_network_rate_is_calculated_per_interface(self) -> None:
        first = SimpleNamespace(
            bytes_sent=100,
            bytes_recv=200,
            packets_sent=1,
            packets_recv=2,
            errin=0,
            errout=0,
            dropin=0,
            dropout=0,
        )
        second = SimpleNamespace(**{**vars(first), 'bytes_sent': 160, 'bytes_recv': 300})
        with patch.object(psutil, 'net_if_stats', return_value={}):
            with patch.object(psutil, 'net_io_counters', return_value={'eth-test': first}):
                initial = self.collector._network_interfaces([], 2)
            with patch.object(psutil, 'net_io_counters', return_value={'eth-test': second}):
                current = self.collector._network_interfaces(initial, 2)
        self.assertEqual(current[0].upload_bytes_per_second, 30)
        self.assertEqual(current[0].download_bytes_per_second, 50)

    def test_inaccessible_filesystem_does_not_break_collection(self) -> None:
        partitions = [
            SimpleNamespace(device='/dev/denied', mountpoint='/denied', fstype='ext4'),
            SimpleNamespace(device='/dev/ok', mountpoint='/ok', fstype='ext4'),
        ]
        usage = SimpleNamespace(total=100, used=40, free=60, percent=40)
        with patch.object(psutil, 'disk_partitions', return_value=partitions), patch.object(
            psutil,
            'disk_usage',
            side_effect=[PermissionError(), usage],
        ):
            filesystems = FilesystemCollector(cache_seconds=0).collect()
        self.assertEqual([filesystem.mountpoint for filesystem in filesystems], ['/ok'])

    def test_swap_schema_contains_real_counters(self) -> None:
        swap = SimpleNamespace(
            total=8_000,
            used=2_000,
            free=6_000,
            percent=25,
            sin=300,
            sout=400,
        )
        with patch.object(psutil, 'swap_memory', return_value=swap):
            metrics = self.collector._swap_metrics()
        self.assertEqual(
            metrics.model_dump(),
            {
                'percent': 25.0,
                'total_bytes': 8_000,
                'used_bytes': 2_000,
                'free_bytes': 6_000,
                'sin': 300,
                'sout': 400,
            },
        )


class ServerMetricsEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.password = secrets.token_urlsafe(24)
        cls.password_hash = hash_password(cls.password)
        cls.secret_key = secrets.token_urlsafe(48)
        cls.state_directory = tempfile.TemporaryDirectory(prefix='sentinel-server-test-')
        with patch.dict(os.environ, cls.build_environment(), clear=True):
            get_settings.cache_clear()
            from app.main import create_app

            cls.create_app = staticmethod(create_app)
            get_settings.cache_clear()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.state_directory.cleanup()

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
            'SENTINEL_APPS_CONFIG': str(Path(__file__).parents[1] / 'apps.example.yml'),
            'SENTINEL_STATE_DB_PATH': str(Path(cls.state_directory.name) / 'state.sqlite3'),
        }

    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, self.build_environment(), clear=True))
        settings = Settings(_env_file=None)
        self.addCleanup(get_settings.cache_clear)
        self.enterContext(patch('app.main.get_settings', return_value=settings))
        self.enterContext(
            patch(
                'app.main.SystemMetricsSampler',
                side_effect=lambda collector, **kwargs: SystemMetricsSampler(collector, 0.02),
            )
        )
        self.enterContext(
            patch(
                'app.main.TopProcessesSampler',
                side_effect=lambda collector, interval_seconds=15: TopProcessesSampler(
                    collector, interval_seconds=60
                ),
            )
        )
        application = self.create_app()
        application.dependency_overrides[get_settings] = lambda: settings
        self.client = self.enterContext(
            TestClient(
                application,
                base_url='http://localhost',
                client=('10.1.13.19', 12345),
            )
        )
        self.sampler: SystemMetricsSampler = application.state.system_metrics_sampler
        self.top_processes_sampler: TopProcessesSampler = application.state.top_processes_sampler
        wait_for_snapshot(self.sampler)
        deadline = time.monotonic() + 15
        while self.top_processes_sampler.current() is None and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertIsNotNone(self.top_processes_sampler.current())

    def authorization_headers(self) -> dict[str, str]:
        response = self.client.post(
            '/api/auth/token',
            json={'username': 'test-user', 'password': self.password},
        )
        self.assertEqual(response.status_code, 200)
        return {'Authorization': f"Bearer {response.json()['access_token']}"}

    def overview_response(self):
        response = self.client.get(
            '/api/server/overview', headers=self.authorization_headers()
        )
        self.assertEqual(response.status_code, 200)
        return response

    def test_overview_requires_authentication(self) -> None:
        self.assertEqual(self.client.get('/api/server/overview').status_code, 401)

    def test_overview_has_expected_structure(self) -> None:
        body = self.overview_response().json()
        self.assertEqual(
            set(body),
            {
                'sampled_at', 'sample_interval_seconds', 'hostname', 'platform',
                'platform_release', 'architecture', 'uptime_seconds', 'boot_time',
                'cpu', 'memory', 'swap', 'disk', 'load', 'network',
                'disk_io',
            },
        )
        self.assertEqual(
            set(body['network']),
            {
                'bytes_sent', 'bytes_received', 'packets_sent', 'packets_received',
                'upload_bytes_per_second', 'download_bytes_per_second',
            },
        )

    def test_overview_only_reads_current_snapshot(self) -> None:
        self.sampler.stop()
        with patch.object(self.sampler._collector, 'collect_overview') as collect:
            first = self.overview_response().json()
            second = self.overview_response().json()
        collect.assert_not_called()
        self.assertEqual(first, second)

    def test_overview_is_temporarily_unavailable_without_snapshot(self) -> None:
        self.sampler.stop()
        with self.sampler._snapshot_lock:
            self.sampler._snapshot = None
        response = self.client.get(
            '/api/server/overview', headers=self.authorization_headers()
        )
        self.assertEqual(response.status_code, 503)

    def test_processes_require_authentication(self) -> None:
        self.assertEqual(self.client.get('/api/server/processes').status_code, 401)

    def test_process_limit_is_applied(self) -> None:
        response = self.client.get(
            '/api/server/processes?limit=2', headers=self.authorization_headers()
        )
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.json()), 2)

    def test_process_limit_cannot_exceed_maximum(self) -> None:
        response = self.client.get(
            '/api/server/processes?limit=51', headers=self.authorization_headers()
        )
        self.assertEqual(response.status_code, 422)

    def test_process_endpoint_reads_cached_snapshot(self) -> None:
        expected = [item.model_dump(mode='json') for item in self.top_processes_sampler.current()]
        with patch.object(psutil, 'process_iter', side_effect=AssertionError('request triggered process scan')) as scan:
            response = self.client.get(
                '/api/server/processes', headers=self.authorization_headers()
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected[:10])
        scan.assert_not_called()
