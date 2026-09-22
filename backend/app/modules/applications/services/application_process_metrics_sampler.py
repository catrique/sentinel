from dataclasses import dataclass
import logging
from math import isfinite
from threading import Event, RLock, Thread
from typing import Callable

import psutil

from app.modules.applications.services.runtime.process_runtime import ProcessRuntime

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ProcessMetricsSnapshot:
    pid: int
    cpu_percent: float | None
    memory_bytes: int | None
    create_time: float | None


@dataclass(slots=True)
class _TrackedProcess:
    process: psutil.Process
    create_time: float | None


ProcessFactory = Callable[[int], psutil.Process]


class ApplicationProcessMetricsSampler:
    """Periodically samples PM2 process PIDs without work in API requests."""

    def __init__(
        self,
        runtime: ProcessRuntime,
        *,
        interval_seconds: float = 2,
        process_factory: ProcessFactory = psutil.Process,
    ) -> None:
        self.runtime = runtime
        self.interval_seconds = interval_seconds
        self.process_factory = process_factory
        self._lock = RLock()
        self._stop_event = Event()
        self._thread: Thread | None = None
        self._tracked: dict[int, _TrackedProcess] = {}
        self._metrics: dict[int, ProcessMetricsSnapshot] = {}

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = Thread(
                target=self._run,
                name='sentinel-application-process-metrics',
                daemon=False,
            )
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            thread = self._thread
            self._stop_event.set()
        if thread is not None:
            thread.join()
        with self._lock:
            if self._thread is thread:
                self._thread = None

    def snapshot(self) -> dict[int, ProcessMetricsSnapshot]:
        with self._lock:
            return dict(self._metrics)

    def collect_once(self) -> None:
        runtime = self.runtime.snapshot()
        active_pids = {
            process.pid
            for process in runtime.processes
            if process.status == 'online' and process.pid is not None
        }
        next_metrics: dict[int, ProcessMetricsSnapshot] = {}

        for pid in active_pids:
            tracked = self._tracked.get(pid)
            try:
                if tracked is None:
                    process = self.process_factory(pid)
                    create_time = self._create_time(process)
                    process.cpu_percent(interval=None)
                    tracked = _TrackedProcess(process, create_time)
                    self._tracked[pid] = tracked
                    cpu_percent = None
                else:
                    current_create_time = self._create_time(tracked.process)
                    if (
                        tracked.create_time is not None
                        and current_create_time is not None
                        and current_create_time != tracked.create_time
                    ):
                        process = self.process_factory(pid)
                        create_time = self._create_time(process)
                        process.cpu_percent(interval=None)
                        tracked = _TrackedProcess(process, create_time)
                        self._tracked[pid] = tracked
                        cpu_percent = None
                    else:
                        measured_cpu = float(
                            tracked.process.cpu_percent(interval=None)
                        )
                        cpu_percent = (
                            max(0.0, measured_cpu)
                            if isfinite(measured_cpu)
                            else None
                        )
                memory_bytes = max(0, int(tracked.process.memory_info().rss))
                next_metrics[pid] = ProcessMetricsSnapshot(
                    pid=pid,
                    cpu_percent=cpu_percent,
                    memory_bytes=memory_bytes,
                    create_time=tracked.create_time,
                )
            except (
                psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess,
                OSError,
                TypeError,
                ValueError,
            ):
                self._tracked.pop(pid, None)

        for stale_pid in set(self._tracked) - active_pids:
            self._tracked.pop(stale_pid, None)

        with self._lock:
            self._metrics = next_metrics

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.collect_once()
            except Exception:
                # Keep the managed sampler alive after an unexpected provider
                # failure; do not expose process details in the log.
                logger.exception('Application process metrics sampling failed')
            self._stop_event.wait(self.interval_seconds)

    @staticmethod
    def _create_time(process: psutil.Process) -> float | None:
        try:
            return float(process.create_time())
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            return None
