import logging
import threading
import time

from fastapi import Request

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
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError('O intervalo de amostragem deve ser positivo.')
        self._collector = collector
        self._interval_seconds = interval_seconds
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
            last_successful_sample_time = current_sample_time


def get_system_metrics_sampler(request: Request) -> SystemMetricsSampler:
    return request.app.state.system_metrics_sampler
