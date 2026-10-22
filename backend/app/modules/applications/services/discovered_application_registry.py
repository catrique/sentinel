"""Merge runtime and Nginx signals without promoting route syntax to apps."""

import hashlib
import re
from dataclasses import replace
from threading import RLock
from time import monotonic
from typing import Any

from app.modules.applications.entities.application import ApplicationDefinition, RuntimeDefinition
from app.modules.applications.services.application_registry import ApplicationRegistry
from app.modules.applications.services.nginx_discovery import NginxDiscovery, NginxRoute
from app.modules.applications.services.runtime.process_runtime import ProcessRuntime, RuntimeSnapshot
from app.modules.requests.services.application_matcher import ApplicationMatch, ApplicationMatcher

_TYPE_ORDER = {'application': 0, 'orphan_route': 1, 'unknown': 2,
               'static_pattern': 3, 'technical_pattern': 4}
_PATTERN_CHARS = re.compile(r'[\[\]{}()*+?|^$]')
_INFRASTRUCTURE = {
    'auditd', 'cron', 'crond', 'dbus', 'getty', 'network', 'networkd', 'polkit',
    'rsyslog', 'ssh', 'sshd', 'systemd', 'udev', 'user-runtime-dir',
}


def identity(name: str) -> str:
    value = re.sub(r'[^a-z0-9]+', '-', name.casefold()).strip('-')
    return value


def _association_identity(name: str) -> str:
    return re.sub(r'-(api|worker|web|frontend|backend|service)$', '', identity(name))


def _friendly(raw_name: str, *, domain: str = '', path: str = '') -> str:
    if path and domain:
        return f'{domain} · {path}'
    value = raw_name.strip()
    value = re.sub(r'^(?:auto:|nginx:)', '', value)
    value = re.sub(r'-(api|worker|web|frontend|backend|service)$', '', value, flags=re.I)
    value = re.sub(r'[_-]+', ' ', value).strip()
    return value.title() if value else 'Aplicação sem nome'


def _safe_regex(pattern: str) -> re.Pattern[str] | None:
    """Compile only bounded, non-nested route regexes; Nginx config is untrusted input."""
    if len(pattern) > 256 or re.search(r'\([^)]*[+*][^)]*\)[+*{]', pattern):
        return None
    try:
        return re.compile(pattern)
    except re.error:
        return None


class DiscoveredApplicationRegistry(ApplicationRegistry):
    def __init__(
        self, runtime: ProcessRuntime, nginx: NginxDiscovery,
        manual_config: dict[str, Any], cache_seconds: float = 15,
    ) -> None:
        self.runtime = runtime
        self.nginx = nginx
        self.manual = ApplicationRegistry.from_config(manual_config)
        self.manual_matcher = ApplicationMatcher.from_config(manual_config)
        self.cache_seconds = cache_seconds
        self._lock = RLock()
        self._cached_at = 0.0
        self._applications: tuple[ApplicationDefinition, ...] = ()
        self._routes: tuple[tuple[NginxRoute, str, re.Pattern[str] | None], ...] = ()
        super().__init__(())

    def list(self) -> tuple[ApplicationDefinition, ...]:
        if not self._cached_at:
            self._refresh()
        with self._lock:
            return self._applications

    def get(self, application_id: str) -> ApplicationDefinition | None:
        if not self._cached_at:
            self._refresh()
        with self._lock:
            return self._by_id.get(application_id)

    def match(self, path: str, host: str = '') -> ApplicationMatch:
        manual = self.manual_matcher.match(path, host)
        if manual.application_id is not None:
            return manual
        if not self._cached_at:
            self._refresh()
        clean_path = path.split('?', 1)[0][:2048]
        host = host.split(':', 1)[0].casefold()
        with self._lock:
            routes = self._routes
            by_id = self._by_id
        matches = [
            (route, application_id, pattern) for route, application_id, pattern in routes
            if (route.domain in ('_', host) or not host
                or (route.domain.startswith('*.') and host.endswith(route.domain[1:])))
            and self._matches_route(route, clean_path, pattern)
        ]
        if not matches:
            return ApplicationMatch(None, 'Não identificado')
        if host:
            domain_rank = max(2 if route.domain == host else 1 if route.domain.startswith('*.') else 0
                              for route, _, _ in matches)
            matches = [item for item in matches
                       if (2 if item[0].domain == host else 1 if item[0].domain.startswith('*.') else 0) == domain_rank]
        # Prefer an exact location, then the longest ^~ prefix. Otherwise Nginx
        # tests regexes in declaration order before using the longest prefix.
        exact = [item for item in matches if item[0].match_mode == 'exact']
        prefixes = [item for item in matches if item[0].match_mode in {'prefix', 'prefix_no_regex'}]
        longest_prefix = max(prefixes, key=lambda item: len(item[0].path)) if prefixes else None
        regex = [item for item in matches if item[0].match_mode in {'regex', 'regex_ci'}]
        pool = exact or ([longest_prefix] if longest_prefix and longest_prefix[0].match_mode == 'prefix_no_regex' else []) or regex or prefixes
        if pool is regex:
            strongest = [pool[0]]
        else:
            longest = max(len(route.path) for route, _, _ in pool)
            strongest = [item for item in pool if len(item[0].path) == longest]
        if len({application_id for _, application_id, _ in strongest}) > 1:
            return ApplicationMatch(None, 'Não identificado')
        route, application_id, _ = max(
            strongest, key=lambda item: (item[0].domain != '_', item[0].match_mode == 'exact')
        )
        application = by_id[application_id]
        return ApplicationMatch(application.id, application.display_name or application.name)

    @staticmethod
    def _matches_route(route: NginxRoute, path: str, pattern: re.Pattern[str] | None) -> bool:
        if route.classification == 'static_pattern':
            return False
        if route.match_mode in {'regex', 'regex_ci'}:
            return bool(pattern and pattern.search(path))
        if route.match_mode == 'exact':
            return path == route.path
        return path.startswith(route.path) if route.path.endswith('/') else (
            path == route.path or path.startswith(route.path + '/')
        )

    def refresh(self) -> None:
        self._refresh(force=True)

    def _refresh(self, force: bool = False) -> None:
        with self._lock:
            if not force and self._cached_at and monotonic() - self._cached_at < self.cache_seconds:
                return
            runtime = self.runtime.snapshot()
            processes = tuple(runtime.processes)
            nginx_snapshot = self.nginx.snapshot()
            routes = nginx_snapshot.routes
            nginx_ports = {route.port for route in routes
                           if route.classification in {'application', 'technical_pattern'} and route.port}

            records: dict[str, ApplicationDefinition] = {}
            aliases: dict[str, set[str]] = {}
            manual_items = self.manual.list()
            for item in manual_items:
                records[item.id] = replace(
                    item, type='application', raw_name=item.name,
                    display_name=item.name, correlation_confidence=0.85,
                    correlation_state='runtime_only' if item.runtime else 'partial',
                )
                aliases.setdefault(identity(item.name), set()).add(item.id)

            for process in processes:
                canonical = identity(process.name)
                technical = not canonical or bool(_PATTERN_CHARS.search(process.name))
                manual_id = next((
                    item.id for item in manual_items
                    if item.runtime and process.name in item.runtime.process_names
                ), None)
                if process.manager == 'systemd' and manual_id is None:
                    # Only application-like units or units with explicit Nginx evidence qualify.
                    if identity(process.name) in _INFRASTRUCTURE:
                        continue
                    if (not getattr(process, 'application_candidate', True)
                            and not nginx_ports.intersection(process.ports)):
                        continue
                if not canonical:
                    canonical = hashlib.sha256(process.name.encode()).hexdigest()[:12]
                matches = aliases.get(canonical, set())
                port_matches = {
                    item.id for item in records.values()
                    if item.type == 'application' and item.runtime and any(
                        set(process.ports).intersection(existing.ports)
                        for existing in processes
                        if existing.name in item.runtime.process_names
                    )
                } if process.manager == 'systemd' and process.ports else set()
                port_match = next(iter(port_matches)) if len(port_matches) == 1 else None
                application_id = (
                    manual_id or port_match or
                    (next(iter(matches)) if len(matches) == 1 else None) or f'auto:{canonical}'
                )
                current = records.get(application_id)
                if current is None:
                    records[application_id] = ApplicationDefinition(
                        application_id, process.name,
                        RuntimeDefinition(process.manager, (process.name,)),
                        sources=(process.manager,),
                        type='technical_pattern' if technical else 'application',
                        raw_name=process.name,
                        display_name=_friendly(process.name),
                        correlation_confidence=0.55,
                        correlation_state='runtime_only',
                    )
                else:
                    old_runtime = current.runtime
                    names = tuple(dict.fromkeys((*(old_runtime.process_names if old_runtime else ()), process.name)))
                    manager = process.manager if old_runtime is None else (
                        old_runtime.type if old_runtime.type == process.manager else 'mixed'
                    )
                    records[application_id] = replace(
                        current,
                        runtime=RuntimeDefinition(manager, names),
                        sources=tuple(dict.fromkeys((*current.sources, process.manager))),
                    )
                if not technical:
                    aliases.setdefault(canonical, set()).add(application_id)
                    association = _association_identity(process.name)
                    if association and association != canonical:
                        aliases.setdefault(association, set()).add(application_id)

            route_map: list[tuple[NginxRoute, str, re.Pattern[str] | None]] = []
            for route in routes:
                if route.classification != 'application' and not (
                    route.classification == 'technical_pattern' and route.port
                ):
                    continue
                manual_match = self.manual_matcher.match(route.path, route.domain)
                score_by_id: dict[str, float] = {}
                for process in processes:
                    process_id = next((
                        item.id for item in manual_items
                        if item.runtime and process.name in item.runtime.process_names
                    ), None) or f'auto:{identity(process.name) or hashlib.sha256(process.name.encode()).hexdigest()[:12]}'
                    if route.port and route.port in process.ports and process_id in records:
                        score_by_id[process_id] = max(score_by_id.get(process_id, 0), 0.98)
                for alias, confidence in self._route_aliases(route):
                    for candidate in aliases.get(alias, ()):
                        score_by_id[candidate] = max(score_by_id.get(candidate, 0), confidence)

                forced_id = manual_match.application_id if manual_match.application_id in records else None
                selected_id, confidence = self._choose_candidate(score_by_id)
                if forced_id:
                    selected_id, confidence = forced_id, 1.0
                regex = _safe_regex(route.path) if route.match_mode in {'regex', 'regex_ci'} else None
                if regex is not None and route.match_mode == 'regex_ci':
                    regex = re.compile(route.path, re.I)

                if selected_id is not None:
                    current = records[selected_id]
                    has_runtime = current.runtime is not None
                    records[selected_id] = replace(
                        current,
                        domains=tuple(dict.fromkeys((*current.domains, route.domain))),
                        routes=tuple(dict.fromkeys((*current.routes, route.path))),
                        sources=tuple(dict.fromkeys((*current.sources, 'nginx'))),
                        correlation_confidence=max(current.correlation_confidence, confidence),
                        correlation_state=('fully_correlated' if has_runtime and confidence >= 0.85
                                           else 'partial' if has_runtime else 'route_only'),
                        route_classifications=tuple(dict.fromkeys((*current.route_classifications, route.classification))),
                    )
                    route_map.append((route, selected_id, regex))
                    continue

                item_type = route.classification
                if item_type == 'application' and route.static:
                    item_type = 'application'
                elif item_type == 'application':
                    item_type = 'orphan_route'
                raw_name = route.path
                key = f'{item_type}:{route.domain.casefold()}:{route.path}'
                prefix = 'auto:static-' if item_type == 'application' else 'nginx:'
                item_id = prefix + hashlib.sha256(key.encode()).hexdigest()[:16]
                display_name = (
                    f'Recursos estáticos · {route.domain}' if item_type == 'static_pattern'
                    else f'Padrão técnico · {route.domain}' if item_type == 'technical_pattern'
                    else _friendly(raw_name, domain=route.domain, path=route.path)
                )
                records[item_id] = ApplicationDefinition(
                    id=item_id, name=display_name, domains=(route.domain,), routes=(route.path,),
                    sources=('nginx',), type=item_type, raw_name=raw_name,
                    display_name=display_name, correlation_confidence=0.0 if item_type in {'static_pattern', 'technical_pattern'} else 0.3,
                    correlation_state=(
                        'route_only' if item_type == 'application' else
                        'pattern_only' if item_type in {'static_pattern', 'technical_pattern'} else
                        'route_only'
                    ),
                    route_classifications=(route.classification,),
                )
                # Orphan literal routes can receive HTTP telemetry. Regexes are only
                # evaluated for known applications after a safe process correlation.
                if item_type in {'application', 'orphan_route'} and route.match_mode not in {'regex', 'regex_ci'}:
                    route_map.append((route, item_id, None))

            normalized: dict[str, ApplicationDefinition] = {}
            for item_id, item in records.items():
                correlation_state = item.correlation_state
                if item.runtime is not None and item.routes:
                    correlation_state = ('fully_correlated' if item.correlation_confidence >= 0.85
                                         else 'partial')
                elif item.runtime is not None:
                    correlation_state = 'runtime_only'
                elif item.routes and item.type == 'application':
                    correlation_state = 'route_only'
                normalized[item_id] = replace(
                    item,
                    display_name=item.display_name or _friendly(item.raw_name or item.name),
                    raw_name=item.raw_name or item.name,
                    discovery_source='+'.join(item.sources) or 'manual',
                    correlation_state=correlation_state,
                )

            self._applications = tuple(sorted(
                normalized.values(),
                key=lambda item: (_TYPE_ORDER.get(item.type, 2), item.display_name or item.name.casefold()),
            ))
            self._by_id = normalized
            self._routes = tuple(route_map)
            self._cached_at = monotonic()

    @staticmethod
    def _choose_candidate(scores: dict[str, float]) -> tuple[str | None, float]:
        if not scores:
            return None, 0.0
        ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        if len(ordered) > 1 and ordered[0][1] - ordered[1][1] < 0.15:
            return None, ordered[0][1]
        return ordered[0]

    @staticmethod
    def _route_aliases(route: NginxRoute) -> tuple[tuple[str, float], ...]:
        values: list[tuple[str, float]] = []
        domain_parts = route.domain.removeprefix('*.').split('.')
        for part in domain_parts[:-1]:
            alias = _association_identity(part)
            if alias and alias not in {'www', 'api', 'www-api'}:
                values.append((alias, 0.72))
        if route.match_mode not in {'regex', 'regex_ci'}:
            first_path = route.path.strip('/').split('/', 1)[0]
            alias = _association_identity(first_path)
            if alias and alias not in {'api', 'assets', 'asset', 'static', 'public'}:
                values.append((alias, 0.58))
        return tuple(values)
