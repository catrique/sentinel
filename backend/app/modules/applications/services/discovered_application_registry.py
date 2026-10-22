"""Merge local process managers and Nginx routes into application identities."""

import hashlib
import re
from dataclasses import replace
from threading import RLock
from time import monotonic
from typing import Any

from app.modules.applications.entities.application import ApplicationDefinition, RuntimeDefinition
from app.modules.applications.services.application_registry import ApplicationRegistry
from app.modules.applications.services.nginx_discovery import NginxDiscovery, NginxRoute
from app.modules.applications.services.runtime.process_runtime import ProcessRuntime
from app.modules.requests.services.application_matcher import ApplicationMatch, ApplicationMatcher


def identity(name: str) -> str:
    value = re.sub(r'[^a-z0-9]+', '-', name.casefold()).strip('-')
    return re.sub(r'-(api|worker|web|frontend|backend|service)$', '', value) or value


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
        self._routes: tuple[tuple[NginxRoute, str], ...] = ()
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
        clean_path = path.split('?', 1)[0]
        host = host.split(':', 1)[0].casefold()
        with self._lock:
            routes = self._routes
            by_id = self._by_id
        matches = [
            (route, application_id) for route, application_id in routes
            if (route.domain in ('_', host) or not host
                or (route.domain.startswith('*.') and host.endswith(route.domain[1:])))
            and (
                clean_path.startswith(route.path)
                if route.path.endswith('/')
                else clean_path == route.path or clean_path.startswith(route.path + '/')
            )
        ]
        if not matches:
            return ApplicationMatch(None, 'Não identificado')
        if not host:
            longest = max(len(route.path) for route, _ in matches)
            if len({application_id for route, application_id in matches
                    if len(route.path) == longest}) > 1:
                return ApplicationMatch(None, 'Não identificado')
        route, application_id = max(matches, key=lambda pair: (len(pair[0].path), pair[0].domain != '_'))
        application = by_id[application_id]
        return ApplicationMatch(application.id, application.name)

    def refresh(self) -> None:
        self._refresh(force=True)

    def _refresh(self, force: bool = False) -> None:
        with self._lock:
            if not force and self._cached_at and monotonic() - self._cached_at < self.cache_seconds:
                return
            processes = self.runtime.snapshot().processes
            routes = self.nginx.snapshot().routes
            route_names = {
                identity(name) for route in routes
                for name in (route.domain.split('.', 1)[0],
                             route.path.strip('/').split('/')[0]) if name
            }
            records: dict[str, ApplicationDefinition] = {
                item.id: item for item in self.manual.list()
            }
            by_identity: dict[str, str] = {}
            for item in records.values():
                by_identity[identity(item.name)] = item.id
            for process in processes:
                manual_id = next((
                    item.id for item in self.manual.list()
                    if item.runtime and process.name in item.runtime.process_names
                ), None)
                canonical = identity(process.name)
                if process.manager == 'systemd' and manual_id is None and canonical not in route_names:
                    continue
                application_id = manual_id or by_identity.get(canonical) or f'auto:{canonical}'
                previous = records.get(application_id)
                if previous is None:
                    records[application_id] = ApplicationDefinition(
                        application_id, process.name,
                        RuntimeDefinition(process.manager, (process.name,)),
                        sources=(process.manager,),
                    )
                elif previous.runtime is None:
                    records[application_id] = replace(
                        previous,
                        runtime=RuntimeDefinition(process.manager, (process.name,)),
                        sources=tuple(dict.fromkeys((*previous.sources, process.manager))),
                    )
                else:
                    manager = (
                        previous.runtime.type if previous.runtime.type == process.manager else 'mixed'
                    )
                    records[application_id] = replace(
                        previous,
                        runtime=RuntimeDefinition(
                            manager,
                            tuple(dict.fromkeys((*previous.runtime.process_names, process.name))),
                        ),
                        sources=tuple(dict.fromkeys((*previous.sources, process.manager))),
                    )
                by_identity[canonical] = application_id

            route_map: list[tuple[NginxRoute, str]] = []
            for route in routes:
                manual_match = self.manual_matcher.match(route.path, route.domain)
                candidates = {
                    by_identity.get(identity(process.name))
                    for process in processes
                    if route.port is not None and route.port in process.ports
                }
                candidates.discard(None)
                if not candidates:
                    route_name = identity(route.path.strip('/').split('/')[0])
                    if route_name in by_identity:
                        candidates.add(by_identity[route_name])
                if not candidates:
                    domain_name = identity(route.domain.split('.', 1)[0])
                    if domain_name in by_identity:
                        candidates.add(by_identity[domain_name])
                if manual_match.application_id in records:
                    application_id = manual_match.application_id
                elif len(candidates) == 1:
                    application_id = next(iter(candidates))
                else:
                    # Ambiguous ports stay separate. Optional apps.yml can set
                    # an explicit request_matching prefix for those deployments.
                    key = route.target or f'{route.domain}:{route.path}'
                    application_id = 'nginx:' + hashlib.sha256(key.encode()).hexdigest()[:12]
                    records.setdefault(application_id, ApplicationDefinition(
                        application_id,
                        route.domain if route.path == '/' else route.path.strip('/'),
                        sources=('nginx',),
                    ))
                application = records[application_id]
                records[application_id] = replace(
                    application,
                    domains=tuple(dict.fromkeys((*application.domains, route.domain))),
                    routes=tuple(dict.fromkeys((*application.routes, route.path))),
                    sources=tuple(dict.fromkeys((*application.sources, 'nginx'))),
                )
                route_map.append((route, application_id))
            self._applications = tuple(records.values())
            self._by_id = records
            self._routes = tuple(route_map)
            self._cached_at = monotonic()
