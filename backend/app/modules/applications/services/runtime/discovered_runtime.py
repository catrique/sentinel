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
                    if self.manager == 'systemd' and value.availability == 'available':
                        value = self._enrich_systemd(executable, value)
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
                active, substate = fields[2].casefold(), fields[3].casefold()
                if active not in {'active', 'failed'} or substate not in {'running', 'failed'}:
                    continue
                status = 'online' if active == 'active' and substate == 'running' else 'errored'
                processes.append(ProcessSnapshot(
                    name, None, status, None, None, None, 0, None, 'systemd',
                    application_candidate=False,
                ))
        return RuntimeSnapshot(self.manager, 'available', tuple(processes))

    def _enrich_systemd(self, executable: str, snapshot: RuntimeSnapshot) -> RuntimeSnapshot:
        """Inspect active/failed units only; system services need application evidence."""
        units = [f'{item.name}.service' for item in snapshot.processes[:100]]
        if not units:
            return snapshot
        try:
            result = subprocess.run(
                [executable, 'show', '--no-pager', '--property=Id,FragmentPath,ExecStart', *units],
                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=5, check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return snapshot
        if result.returncode != 0 or len(result.stdout) > 2_000_000:
            return snapshot
        details: dict[str, dict[str, str]] = {}
        current: dict[str, str] = {}
        unit_id = ''
        for line in result.stdout.splitlines() + ['Id=']:
            key, separator, value = line.partition('=')
            if not separator:
                continue
            if key == 'Id':
                if unit_id:
                    details[unit_id.removesuffix('.service')] = current
                unit_id, current = value, {}
            elif key in {'FragmentPath', 'ExecStart'}:
                current[key] = value
        enriched = []
        for process in snapshot.processes:
            metadata = details.get(process.name, {})
            fragment = metadata.get('FragmentPath', '').replace('\\', '/')
            command = metadata.get('ExecStart', '')
            executable_match = re.search(r'\bpath=([^ ;}]+)', command)
            command_path = executable_match.group(1).replace('\\', '/') if executable_match else ''
            command_name = command_path.rsplit('/', 1)[-1].casefold()
            custom_unit = fragment.startswith(('/etc/systemd/system/', '/usr/local/lib/systemd/system/'))
            app_command = command_name in {
                'node', 'npm', 'yarn', 'pnpm', 'bun', 'deno', 'python', 'python3',
                'gunicorn', 'uvicorn', 'uwsgi', 'java', 'dotnet', 'ruby', 'puma',
                'php', 'php-fpm', 'go', 'celery', 'artisan',
            } or any(path in command for path in ('/opt/', '/srv/', '/home/', '/var/www/'))
            ports = tuple(sorted({int(value) for value in re.findall(
                r'(?:--port(?:=|\s+)|--listen(?:=|\s+)|(?:^|\s)-p\s+|PORT=)(\d{1,5})', command
            ) if 1 <= int(value) <= 65535}))
            internal = _is_systemd_infrastructure(process.name)
            evidence = tuple(value for value, matched in (
                ('custom_unit_path', custom_unit), ('application_command', app_command),
            ) if matched)
            enriched.append(ProcessSnapshot(
                process.name, process.pid, process.status, process.cpu_percent, process.memory_bytes,
                process.uptime_seconds, process.restart_count, process.last_start_at,
                process.manager, ports, bool(evidence) and not internal, evidence,
            ))
        return RuntimeSnapshot(snapshot.manager, snapshot.availability, tuple(enriched), snapshot.providers)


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
            'systemctl', 'list-units', '--type=service', '--state=running,failed',
            '--no-legend', '--plain', '--no-pager'
        ], cache_seconds),
    ))


def _is_systemd_infrastructure(name: str) -> bool:
    value = name.casefold().removesuffix('.service')
    exact = {
        'accounts-daemon', 'avahi-daemon', 'bluetooth', 'containerd', 'cron', 'crond',
        'cups', 'dbus', 'docker', 'fail2ban', 'firewalld', 'getty', 'irqbalance',
        'mariadb', 'modemmanager', 'multipathd', 'mysql', 'nginx', 'networkmanager',
        'polkit', 'postgresql', 'redis', 'redis-server', 'rsyslog', 'snapd', 'ssh',
        'sshd', 'udev',
    }
    return value in exact or value.startswith((
        'systemd-', 'user@', 'session-', 'getty@', 'serial-getty@', 'apt-daily',
        'apt-daily-upgrade', 'lvm2-', 'rpc-',
    ))
