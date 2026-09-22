from typing import Iterable

import psutil

from app.modules.database.queries.database_schema import MysqlProcessMetrics

PROCESS_ERRORS = (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess)


class MysqlProcessMonitor:
    def __init__(self, process_names: Iterable[str]) -> None:
        self._names = {self._normalize_name(name) for name in process_names}
        self._process: psutil.Process | None = None

    def collect(self) -> MysqlProcessMetrics | None:
        process = self._current_process()
        if process is None:
            return None
        try:
            return MysqlProcessMetrics(
                pid=process.pid,
                name=process.name(),
                cpu_percent=max(0.0, float(process.cpu_percent(interval=None))),
                memory_bytes=max(0, int(process.memory_info().rss)),
            )
        except PROCESS_ERRORS:
            self._process = None
            return None

    def _current_process(self) -> psutil.Process | None:
        if self._process is not None:
            try:
                if self._process.is_running() and self._normalize_name(self._process.name()) in self._names:
                    return self._process
            except PROCESS_ERRORS:
                pass
            self._process = None
        for process in psutil.process_iter(['name']):
            try:
                if self._normalize_name(process.info.get('name') or '') in self._names:
                    process.cpu_percent(interval=None)
                    self._process = process
                    return process
            except PROCESS_ERRORS:
                continue
        return None

    @staticmethod
    def _normalize_name(name: str) -> str:
        return name.casefold().removesuffix('.exe')
