import logging
import threading
import hashlib

from app.modules.requests.repositories.nginx_access_log_repository import NginxAccessLogRepository

logger = logging.getLogger(__name__)


def source_set_id(snapshot) -> str:
    ids = sorted(str(item.get('id')) for item in snapshot.source_diagnostics if item.get('id'))
    return hashlib.sha256(','.join(ids).encode()).hexdigest()[:16] if ids else 'unconfigured'


class NginxLogSampler:
    def __init__(self, repository: NginxAccessLogRepository, interval_seconds: float,
                 state_store=None) -> None:
        self.repository = repository
        self.interval_seconds = interval_seconds
        self.state_store = state_store
        self._last_observed_bucket: tuple[str, str] | None = None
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
                snapshot = self.repository.refresh()
                if self.state_store and snapshot.state in {'available', 'empty'} and snapshot.source_readable:
                    from datetime import datetime, timezone
                    now = datetime.now(timezone.utc)
                    bucket = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0).isoformat()
                    source = source_set_id(snapshot)
                    if (source, bucket) != self._last_observed_bucket:
                        self.state_store.record_telemetry_observation(now, source)
                        self._last_observed_bucket = (source, bucket)
            except Exception:
                logger.exception('Falha na coleta do log Nginx.')
            self._stop.wait(self.interval_seconds)
