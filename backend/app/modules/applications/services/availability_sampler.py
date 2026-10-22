"""Record application state transitions independently of HTTP requests."""

import logging
import threading

from app.core.state_store import StateStore
from app.modules.applications.services.application_registry import ApplicationRegistry
from app.modules.applications.services.runtime.process_runtime import ProcessRuntime

logger = logging.getLogger(__name__)


class AvailabilitySampler:
    def __init__(self, registry: ApplicationRegistry, runtime: ProcessRuntime,
                 store: StateStore, interval_seconds: float,
                 failure_threshold: int = 2) -> None:
        self.registry = registry
        self.runtime = runtime
        self.store = store
        self.interval_seconds = interval_seconds
        self.failure_threshold = max(1, failure_threshold)
        self._offline_counts: dict[str, int] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def sample_once(self) -> None:
        if hasattr(self.registry, 'refresh'):
            self.registry.refresh()
        applications = self.registry.list()
        snapshot = self.runtime.snapshot()
        for application in applications:
            if application.type != 'application':
                continue
            definition = application.runtime
            if definition is None:
                status = 'unknown'
            elif snapshot.providers.get(definition.type, snapshot.availability) == 'unavailable':
                status = 'unknown'
            else:
                processes = [process for process in snapshot.processes
                             if process.name in definition.process_names
                             and (definition.type == 'mixed' or process.manager == definition.type)]
                online = sum(process.status == 'online' for process in processes)
                status = ('online' if processes and online == len(processes)
                          else 'degraded' if online else 'offline')
            if status == 'offline':
                count = self._offline_counts.get(application.id, 0) + 1
                self._offline_counts[application.id] = count
                if count < self.failure_threshold:
                    continue
            else:
                self._offline_counts.pop(application.id, None)
            self.store.record_availability(application.id, status)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name='availability-sampler', daemon=True)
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
                logger.exception('Falha na coleta de disponibilidade.')
            self._stop.wait(self.interval_seconds)
