"""Read only conservative Nginx route discovery.

Unsupported directives remain unknown; no Nginx command or reload is issued.
"""

import re
import glob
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
    match_mode: str = 'prefix'
    classification: str = 'application'
    static: bool = False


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
        nginx_conf = self.config_dir / 'nginx.conf'
        if not nginx_conf.is_file():
            return NginxDiscoverySnapshot('missing', (), ())
        try:
            paths = [nginx_conf]
        except OSError:
            return NginxDiscoverySnapshot('inaccessible', (), ())
        seen: set[Path] = set()
        while paths and len(seen) < 200:
            path = paths.pop(0)
            try:
                canonical = path.resolve()
            except OSError:
                continue
            if canonical in seen:
                continue
            seen.add(canonical)
            try:
                if not path.is_file() or path.stat().st_size > 1_000_000:
                    continue
                content = path.read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            readable += 1
            # Follow only files included by the active configuration. A broad
            # recursive scan also sees disabled sites under sites-available.
            without_comments = re.sub(r'(?m)^\s*#.*$', '', content)
            for pattern in re.findall(r'\binclude\s+([^;\s]+)\s*;', without_comments):
                target = Path(pattern)
                if not target.is_absolute():
                    target = self.config_dir / target
                paths.extend(Path(item) for item in sorted(glob.glob(str(target)))[:200])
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
                    current_server = {'domains': [], 'locations': [], 'root': False}
                if keyword == 'location' and current_server is not None:
                    parts = value.split()
                    modifier = parts[0] if parts and parts[0] in {'=', '^~', '~', '~*'} else ''
                    current_location = {
                        'path': parts[-1] if parts else '/', 'target': None,
                        'match_mode': 'regex_ci' if modifier == '~*' else 'regex' if modifier == '~' else 'exact' if modifier == '=' else 'prefix_no_regex' if modifier == '^~' else 'prefix',
                        'static': False,
                    }
                continue
            if token == '}':
                if not stack:
                    continue
                keyword, _ = stack.pop()
                if keyword == 'location' and current_server is not None and current_location:
                    current_server['locations'].append(current_location)
                    current_location = None
                elif keyword == 'server' and current_server is not None:
                    if current_server['root'] and not any(location['path'] == '/' and
                                                           location['match_mode'] in {'prefix', 'prefix_no_regex'}
                                                           for location in current_server['locations']):
                        current_server['locations'].append({
                            'path': '/', 'target': None, 'match_mode': 'prefix', 'static': True,
                        })
                    for domain in current_server['domains'] or ['_']:
                        for location in current_server['locations']:
                            target = location['target']
                            parsed = urlsplit(target) if target else None
                            port = parsed.port if parsed and parsed.hostname else None
                            if port is None and parsed and parsed.hostname:
                                port = upstreams.get(parsed.hostname)
                            path = location['path']
                            raw_static = bool(re.search(
                                r'(?i)\\?\.(?:css|js|mjs|map|png|jpe?g|gif|svg|ico|webp|woff2?|ttf|eot|pdf|zip)',
                                path,
                            ))
                            static = bool(location['static'] or raw_static or (
                                location['match_mode'] not in {'regex', 'regex_ci'}
                                and re.match(r'^/(?:assets?|static|public|media|fonts?)(?:/|$)', path, re.I)
                            ))
                            asset_prefix = bool(re.match(
                                r'^/(?:assets?|static|public|media|fonts?)(?:/|$)', path, re.I
                            ))
                            classification = (
                                'static_pattern' if raw_static or (static and location['match_mode'] in {'regex', 'regex_ci'})
                                else 'technical_pattern' if location['match_mode'] in {'regex', 'regex_ci'}
                                else 'static_pattern' if asset_prefix or raw_static
                                else 'application'
                            )
                            routes.append(NginxRoute(
                                domain, path, target, port, location['match_mode'],
                                classification, static,
                            ))
                    current_server = None
                continue
            keyword, _, value = statement.partition(' ')
            if keyword == 'server_name' and current_server is not None:
                current_server['domains'].extend(
                    name for name in value.split() if name != '_'
                )
            elif keyword == 'proxy_pass' and current_location is not None:
                current_location['target'] = value
            elif keyword in {'root', 'alias'} and current_location is not None:
                current_location['static'] = True
            elif keyword == 'root' and current_server is not None and current_location is None:
                current_server['root'] = True
            elif keyword == 'access_log':
                parts = value.split()
                if parts and parts[0].startswith('/'):
                    logs.add(Path(parts[0]))
            elif keyword == 'server' and stack and stack[-1][0] == 'upstream':
                parsed = value.split(':')
                if len(parsed) == 2 and parsed[1].isdigit():
                    upstreams[stack[-1][1]] = int(parsed[1])
        return routes, logs
