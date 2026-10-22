import logging
import threading
import time
from pathlib import Path

from fastapi import Request
from app.core.state_store import StateStore

from app.modules.server.collectors.system_metrics_collector import (
    SystemMetricsCollector,
)
from app.modules.server.queries.get_server_overview.get_server_overview_schema import (
    ServerOverviewResponse,
)

logger = logging.getLogger(__name__)

SYSTEM_METRICS_SAMPLE_INTERVAL_SECONDS = 1.0


class SystemMetricsSampler:
    def __init__(
        self,
        collector: SystemMetricsCollector,
        interval_seconds: float = SYSTEM_METRICS_SAMPLE_INTERVAL_SECONDS,
        state_store: StateStore | None = None,
        persistence_interval_seconds: float = 60,
        backup_path: Path | None = None,
        backup_interval_seconds: int = 86400,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError('O intervalo de amostragem deve ser positivo.')
        self._collector = collector
        self._interval_seconds = interval_seconds
        self._state_store = state_store
        self._persistence_interval_seconds = persistence_interval_seconds
        self._last_persisted = 0.0
        self._backup_path = backup_path or (state_store.path.with_suffix('.backup.sqlite3') if state_store else None)
        self._backup_interval_seconds = backup_interval_seconds
        self._last_backup = 0.0
        self._snapshot: ServerOverviewResponse | None = None
        self._snapshot_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            name='system-metrics-sampler',
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=max(1.0, self._interval_seconds * 2))
            if thread.is_alive():
                logger.warning('O sampler de métricas não encerrou dentro do prazo.')
                return
        self._thread = None

    def get_snapshot(self) -> ServerOverviewResponse | None:
        with self._snapshot_lock:
            return self._snapshot

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._collector.prime_cpu()
                break
            except Exception:
                logger.exception('Falha ao inicializar a amostragem de CPU.')
                if self._stop_event.wait(self._interval_seconds):
                    return

        last_successful_sample_time = time.monotonic()
        while not self._stop_event.wait(self._interval_seconds):
            current_sample_time = time.monotonic()
            elapsed = current_sample_time - last_successful_sample_time
            try:
                previous = self.get_snapshot()
                snapshot = self._collector.collect_overview(previous, elapsed)
            except Exception:
                logger.exception('Falha isolada ao coletar métricas do sistema.')
                continue
            with self._snapshot_lock:
                self._snapshot = snapshot
            if self._state_store and current_sample_time - self._last_persisted >= self._persistence_interval_seconds:
                try:
                    self._state_store.record_metric('host', {
                        'cpu_percent': snapshot.cpu.percent,
                        'memory_percent': snapshot.memory.percent,
                        'disk_percent': snapshot.disk.percent,
                        'swap_percent': snapshot.swap.percent,
                        'network_upload_bytes_per_second': snapshot.network.upload_bytes_per_second,
                        'network_download_bytes_per_second': snapshot.network.download_bytes_per_second,
                    }, snapshot.sampled_at)
                    self._last_persisted = current_sample_time
                    if self._backup_path and current_sample_time - self._last_backup >= self._backup_interval_seconds:
                        self._state_store.backup_to(self._backup_path)
                        self._last_backup = current_sample_time
                except Exception:
                    logger.exception('Falha ao persistir agregados do host.')
            last_successful_sample_time = current_sample_time


def get_system_metrics_sampler(request: Request) -> SystemMetricsSampler:
    return request.app.state.system_metrics_sampler
