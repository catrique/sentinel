"""Read only conservative Nginx route discovery.

Unsupported directives remain unknown; no Nginx command or reload is issued.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class NginxRoute:
    domain: str
    path: str
    target: str | None
    port: int | None


@dataclass(frozen=True, slots=True)
class NginxDiscoverySnapshot:
    state: str
    routes: tuple[NginxRoute, ...]
    access_logs: tuple[Path, ...]


class NginxDiscovery:
    def __init__(self, config_dir: Path, cache_seconds: float = 30) -> None:
        self.config_dir = config_dir
        self.cache_seconds = cache_seconds
        self._lock = Lock()
        self._cached: NginxDiscoverySnapshot | None = None
        self._cached_at = 0.0

    def snapshot(self) -> NginxDiscoverySnapshot:
        with self._lock:
            if self._cached and monotonic() - self._cached_at < self.cache_seconds:
                return self._cached
            value = self._collect()
            self._cached, self._cached_at = value, monotonic()
            return value

    def current(self) -> NginxDiscoverySnapshot:
        with self._lock:
            return self._cached or NginxDiscoverySnapshot('pending', (), ())

    def _collect(self) -> NginxDiscoverySnapshot:
        if not self.config_dir.is_dir():
            return NginxDiscoverySnapshot('missing', (), ())
        routes: list[NginxRoute] = []
        logs: set[Path] = set()
        readable = 0
        try:
            paths = set(self.config_dir.rglob('*.conf'))
            # Debian/Ubuntu sites-enabled entries commonly omit the .conf suffix.
            for directory in ('sites-enabled', 'conf.d'):
                root = self.config_dir / directory
                if root.is_dir():
                    paths.update(path for path in root.iterdir() if path.is_file())
            paths = sorted(paths)[:200]
            nginx_conf = self.config_dir / 'nginx.conf'
            if nginx_conf.is_file() and nginx_conf not in paths:
                paths.insert(0, nginx_conf)
        except OSError:
            return NginxDiscoverySnapshot('inaccessible', (), ())
        for path in paths:
            try:
                if not path.is_file() or path.stat().st_size > 1_000_000:
                    continue
                content = path.read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            readable += 1
            found_routes, found_logs = self.parse(content)
            routes.extend(found_routes)
            logs.update(found_logs)
        state = 'available' if readable else 'inaccessible'
        return NginxDiscoverySnapshot(state, tuple(dict.fromkeys(routes)), tuple(sorted(logs)))

    @staticmethod
    def parse(content: str) -> tuple[list[NginxRoute], set[Path]]:
        # Nginx configuration is not a general grammar. Only simple server,
        # location, proxy_pass, server_name and access_log directives are used.
        content = re.sub(r'(?m)^\s*#.*$', '', content)
        tokens = re.split(r'([{};])', content)
        stack: list[tuple[str, str]] = []
        current_server: dict | None = None
        current_location: dict | None = None
        routes: list[NginxRoute] = []
        logs: set[Path] = set()
        upstreams: dict[str, int] = {}
        buffer = ''
        for token in tokens:
            if token not in ('{', '}', ';'):
                buffer += token
                continue
            statement = ' '.join(buffer.split())
            buffer = ''
            if token == '{':
                keyword, _, value = statement.partition(' ')
                stack.append((keyword, value))
                if keyword == 'server' and not any(item[0] == 'upstream' for item in stack[:-1]):
                    current_server = {'domains': [], 'locations': []}
                if keyword == 'location' and current_server is not None:
                    parts = value.split()
                    current_location = {'path': parts[-1] if parts else '/', 'target': None}
                continue
            if token == '}':
                if not stack:
                    continue
                keyword, _ = stack.pop()
                if keyword == 'location' and current_server is not None and current_location:
                    current_server['locations'].append(current_location)
                    current_location = None
                elif keyword == 'server' and current_server is not None:
                    for domain in current_server['domains'] or ['_']:
                        for location in current_server['locations']:
                            target = location['target']
                            parsed = urlsplit(target) if target else None
                            port = parsed.port if parsed and parsed.hostname else None
                            if port is None and parsed and parsed.hostname:
                                port = upstreams.get(parsed.hostname)
                            routes.append(NginxRoute(domain, location['path'], target, port))
                    current_server = None
                continue
            keyword, _, value = statement.partition(' ')
            if keyword == 'server_name' and current_server is not None:
                current_server['domains'].extend(
                    name for name in value.split() if name != '_'
                )
            elif keyword == 'proxy_pass' and current_location is not None:
                current_location['target'] = value
            elif keyword == 'access_log':
                parts = value.split()
                if len(parts) >= 2 and parts[1] == 'sentinel_json' and parts[0].startswith('/'):
                    logs.add(Path(parts[0]))
            elif keyword == 'server' and stack and stack[-1][0] == 'upstream':
                parsed = value.split(':')
                if len(parsed) == 2 and parsed[1].isdigit():
                    upstreams[stack[-1][1]] = int(parsed[1])
        return routes, logs
