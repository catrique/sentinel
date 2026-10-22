"""Shared top-process snapshot; HTTP handlers do no psutil process scan."""

import logging
import threading

from fastapi import Request

from app.modules.server.collectors.system_metrics_collector import SystemMetricsCollector
from app.modules.server.queries.get_top_processes.get_top_processes_schema import ProcessMetrics

logger = logging.getLogger(__name__)


class TopProcessesSampler:
    def __init__(self, collector: SystemMetricsCollector, interval_seconds: float = 15) -> None:
        self.collector = collector
        self.interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._snapshot: list[ProcessMetrics] | None = None
        self._thread: threading.Thread | None = None

    def current(self) -> list[ProcessMetrics] | None:
        with self._lock:
            return list(self._snapshot) if self._snapshot is not None else None

    def sample_once(self) -> None:
        value = self.collector.collect_top_processes(50)
        with self._lock:
            self._snapshot = value

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name='top-processes-sampler', daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=max(1, self.interval_seconds * 2))
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.sample_once()
            except Exception:
                logger.exception('Falha na amostragem de processos do host.')
            self._stop.wait(self.interval_seconds)


def get_top_processes_sampler(request: Request) -> TopProcessesSampler:
    return request.app.state.top_processes_sampler
