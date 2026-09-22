from pathlib import PureWindowsPath
from typing import Iterable

import psutil

from app.modules.database.queries.database_schema import MysqlProcessMetrics
from app.modules.database.services.mysql_diagnostics import MysqlDiagnostics
from app.modules.database.services.mysql_values import optional_float, optional_integer

PROCESS_ERRORS = (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError)


class MysqlProcessMonitor:
    def __init__(self, process_names: Iterable[str]) -> None:
        self._names = {self._normalize_name(name) for name in process_names}
        self._process: psutil.Process | None = None
        self._name: str | None = None
        self._cpu_primed = False
        self._diagnostics = MysqlDiagnostics()

    def collect(self) -> MysqlProcessMetrics | None:
        process = self._current_process()
        if process is None:
            return None
        cpu = None
        memory = None
        try:
            value = optional_float(process.cpu_percent(interval=None))
            if self._cpu_primed:
                cpu = value
            self._cpu_primed = value is not None
            self._diagnostics.succeeded('process.cpu')
        except (psutil.NoSuchProcess, psutil.ZombieProcess) as error:
            self._process = None
            self._cpu_primed = False
            self._diagnostics.failed('process.cpu', error)
            return None
        except PROCESS_ERRORS as error:
            self._cpu_primed = False
            self._diagnostics.failed('process.cpu', error)
        try:
            memory = optional_integer(process.memory_info().rss)
            self._diagnostics.succeeded('process.memory')
        except (psutil.NoSuchProcess, psutil.ZombieProcess) as error:
            self._process = None
            self._cpu_primed = False
            self._diagnostics.failed('process.memory', error)
            return None
        except PROCESS_ERRORS as error:
            self._diagnostics.failed('process.memory', error)
        return MysqlProcessMetrics(
            pid=process.pid, name=self._name, cpu_percent=cpu, memory_bytes=memory,
        )

    def _match(self, process: psutil.Process) -> str | None:
        # Access fields separately: name access may fail while exe works.
        for read in (process.name, process.exe):
            try:
                name = self._normalize_name(read())
                if name in self._names:
                    return name
            except PROCESS_ERRORS:
                continue
        return None

    def _current_process(self) -> psutil.Process | None:
        if self._process is not None:
            try:
                if self._process.is_running():
                    return self._process
            except PROCESS_ERRORS:
                pass
            self._process = None
        self._cpu_primed = False
        candidates = []
        try:
            for process in psutil.process_iter():
                name = self._match(process)
                if name is not None:
                    candidates.append((process, name))
        except PROCESS_ERRORS as error:
            self._diagnostics.failed('process.discovery', error)
        if not candidates:
            return None
        self._diagnostics.succeeded('process.discovery')
        pids = {process.pid for process, _ in candidates}

        def priority(candidate):
            process, _ = candidate
            try:
                child = process.ppid() in pids
            except PROCESS_ERRORS:
                child = True
            try:
                started = process.create_time()
            except PROCESS_ERRORS:
                started = float('inf')
            return child, started, process.pid

        # Prefer no candidate as parent, then oldest start and lowest PID.
        # Keep that process until it exits; never sum unrelated instances.
        self._process, self._name = min(candidates, key=priority)
        return self._process

    @staticmethod
    def _normalize_name(name: str) -> str:
        # PureWindowsPath accepts both path separators, also on Linux.
        return PureWindowsPath(name).name.casefold().removesuffix('.exe')
