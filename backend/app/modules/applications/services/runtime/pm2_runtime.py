import json
import shutil
import subprocess
from datetime import datetime, timezone
from threading import RLock
from time import monotonic
from typing import Any, Callable

from app.modules.applications.services.runtime.process_runtime import (
    ProcessRuntime,
    ProcessSnapshot,
    RuntimeSnapshot,
)

CommandRunner = Callable[..., subprocess.CompletedProcess[str]]
MAX_STDOUT_CHARS = 5_000_000


class Pm2Runtime(ProcessRuntime):
    def __init__(
        self,
        *,
        timeout_seconds: float = 3.0,
        cache_seconds: float = 3.0,
        runner: CommandRunner = subprocess.run,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.cache_seconds = cache_seconds
        self.runner = runner
        self._lock = RLock()
        self._cached: RuntimeSnapshot | None = None
        self._cached_at = 0.0

    def snapshot(self) -> RuntimeSnapshot:
        with self._lock:
            now = monotonic()
            if self._cached is not None and now - self._cached_at < self.cache_seconds:
                return self._cached
            snapshot = self._collect()
            self._cached = snapshot
            self._cached_at = now
            return snapshot

    def _collect(self) -> RuntimeSnapshot:
        executable = shutil.which('pm2')
        # Windows PM2 launchers are batch files and require a shell. Observability
        # never enables a shell merely to execute them.
        if executable is None or executable.lower().endswith(('.cmd', '.bat')):
            return RuntimeSnapshot('pm2', 'unavailable', ())
        try:
            completed = self.runner(
                [executable, 'jlist'],
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=self.timeout_seconds,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return RuntimeSnapshot('pm2', 'unavailable', ())
        if completed.returncode != 0 or len(completed.stdout) > MAX_STDOUT_CHARS:
            return RuntimeSnapshot('pm2', 'unavailable', ())
        return self.parse_jlist(completed.stdout)

    @classmethod
    def parse_jlist(cls, payload: str) -> RuntimeSnapshot:
        try:
            data = json.loads(payload)
        except (json.JSONDecodeError, TypeError):
            return RuntimeSnapshot('pm2', 'unavailable', ())
        if not isinstance(data, list):
            return RuntimeSnapshot('pm2', 'unavailable', ())
        processes = tuple(
            process
            for item in data
            if isinstance(item, dict)
            and (process := cls._parse_process(item)) is not None
        )
        return RuntimeSnapshot('pm2', 'available', processes)

    @classmethod
    def _parse_process(cls, item: dict[str, Any]) -> ProcessSnapshot | None:
        environment = item.get('pm2_env')
        monitoring = item.get('monit')
        environment = environment if isinstance(environment, dict) else {}
        monitoring = monitoring if isinstance(monitoring, dict) else {}
        name = item.get('name') or environment.get('name')
        if not isinstance(name, str) or not name.strip():
            return None
        started_at = cls._timestamp(environment.get('pm_uptime'))
        status = environment.get('status')
        normalized_status = (
            'online'
            if status == 'online'
            else 'errored'
            if status in {'errored', 'launching'}
            else 'offline'
        )
        now = datetime.now(timezone.utc)
        uptime_seconds = (
            max(0, int((now - started_at).total_seconds())) if started_at else None
        )
        pid = cls._integer(item.get('pid'))
        return ProcessSnapshot(
            name=name.strip(),
            pid=pid if pid and pid > 0 else None,
            status=normalized_status,
            cpu_percent=max(0.0, cls._number(monitoring.get('cpu'))),
            memory_bytes=max(0, cls._integer(monitoring.get('memory')) or 0),
            uptime_seconds=uptime_seconds,
            restart_count=max(0, cls._integer(environment.get('restart_time')) or 0),
            last_restart_at=started_at,
        )

    @staticmethod
    def _timestamp(value: Any) -> datetime | None:
        number = Pm2Runtime._number(value)
        if number <= 0:
            return None
        try:
            return datetime.fromtimestamp(number / 1_000, timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None

    @staticmethod
    def _integer(value: Any) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return None

    @staticmethod
    def _number(value: Any) -> float:
        try:
            return float(value)
        except (TypeError, ValueError, OverflowError):
            return 0.0
