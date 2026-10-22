"""Optional process managers, queried without shell or privileged socket changes."""

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from threading import Lock
from time import monotonic

from app.modules.applications.services.runtime.process_runtime import (
    ProcessRuntime, ProcessSnapshot, RuntimeSnapshot,
)


class CommandRuntime(ProcessRuntime):
    def __init__(self, manager: str, command: list[str], cache_seconds: float = 15) -> None:
        self.manager = manager
        self.command = command
        self.cache_seconds = cache_seconds
        self._cached: RuntimeSnapshot | None = None
        self._cached_at = 0.0
        self._lock = Lock()

    def snapshot(self) -> RuntimeSnapshot:
        with self._lock:
            if self._cached is not None and monotonic() - self._cached_at < self.cache_seconds:
                return self._cached
            executable = shutil.which(self.command[0])
            if executable is None or executable.lower().endswith(('.cmd', '.bat')):
                value = RuntimeSnapshot(self.manager, 'unavailable', ())
            else:
                try:
                    result = subprocess.run(
                        [executable, *self.command[1:]], capture_output=True, text=True,
                        encoding='utf-8', errors='replace', timeout=5, check=False,
                    )
                    value = (
                        self._parse(result.stdout)
                        if result.returncode == 0 and len(result.stdout) <= 2_000_000
                        else RuntimeSnapshot(self.manager, 'unavailable', ())
                    )
                except (OSError, subprocess.SubprocessError):
                    value = RuntimeSnapshot(self.manager, 'unavailable', ())
            self._cached, self._cached_at = value, monotonic()
            return value

    def current(self) -> RuntimeSnapshot:
        with self._lock:
            return self._cached or RuntimeSnapshot(self.manager, 'unavailable', ())

    def _parse(self, output: str) -> RuntimeSnapshot:
        processes = []
        if self.manager == 'docker':
            for line in output.splitlines():
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                name = item.get('Names')
                if not isinstance(name, str) or not name:
                    continue
                state = str(item.get('State') or '').lower()
                status = 'online' if state == 'running' else 'offline'
                published = str(item.get('Ports') or '')
                port_numbers = re.findall(r'(?<!\d)(\d{1,5})/tcp', published)
                port_numbers += re.findall(r':(\d{1,5})->\d{1,5}/tcp', published)
                ports = tuple(sorted({int(port) for port in port_numbers
                                      if 1 <= int(port) <= 65535}))
                processes.append(ProcessSnapshot(
                    name, None, status, None, None, None, 0, None, 'docker', ports
                ))
        else:
            for line in output.splitlines():
                fields = line.lstrip('● ').split(None, 4)
                if len(fields) < 4 or not fields[0].endswith('.service'):
                    continue
                name = fields[0].removesuffix('.service')
                if name.startswith(('systemd-', 'user@', 'session-', 'dbus')):
                    continue
                status = 'online' if fields[3] == 'running' else 'errored' if fields[2] == 'failed' else 'offline'
                processes.append(ProcessSnapshot(
                    name, None, status, None, None, None, 0, None, 'systemd'
                ))
        return RuntimeSnapshot(self.manager, 'available', tuple(processes))


class CompositeRuntime(ProcessRuntime):
    def __init__(self, runtimes: tuple[ProcessRuntime, ...]) -> None:
        self.runtimes = runtimes

    def snapshot(self) -> RuntimeSnapshot:
        snapshots = [runtime.snapshot() for runtime in self.runtimes]
        return RuntimeSnapshot(
            'mixed',
            'available' if any(item.availability == 'available' for item in snapshots) else 'unavailable',
            tuple(process for item in snapshots for process in item.processes),
            {item.manager: item.availability for item in snapshots},
        )

    def current(self) -> RuntimeSnapshot:
        snapshots = [runtime.current() for runtime in self.runtimes]
        return RuntimeSnapshot(
            'mixed',
            'available' if any(item.availability == 'available' for item in snapshots) else 'unavailable',
            tuple(process for item in snapshots for process in item.processes),
            {item.manager: item.availability for item in snapshots},
        )


def optional_runtime(cache_seconds: float = 15) -> CompositeRuntime:
    from app.modules.applications.services.runtime.pm2_runtime import Pm2Runtime

    return CompositeRuntime((
        Pm2Runtime(cache_seconds=cache_seconds),
        CommandRuntime('docker', ['docker', 'ps', '-a', '--format', '{{json .}}'], cache_seconds),
        CommandRuntime('systemd', [
            'systemctl', 'list-units', '--all', '--type=service', '--no-legend', '--plain'
        ], cache_seconds),
    ))
