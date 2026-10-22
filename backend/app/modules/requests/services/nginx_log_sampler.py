import logging
import threading

from app.modules.requests.repositories.nginx_access_log_repository import NginxAccessLogRepository

logger = logging.getLogger(__name__)


class NginxLogSampler:
    def __init__(self, repository: NginxAccessLogRepository, interval_seconds: float) -> None:
        self.repository = repository
        self.interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name='nginx-log-sampler', daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=max(1, 2 * self.interval_seconds))
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.repository.refresh()
            except Exception:
                logger.exception('Falha na coleta do log Nginx.')
            self._stop.wait(self.interval_seconds)
