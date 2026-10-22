from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RuntimeDefinition:
    type: str
    process_names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DeploymentDefinition:
    backend_path: Path | None = None
    frontend_path: Path | None = None

    @property
    def paths(self) -> tuple[Path, ...]:
        return tuple(
            path for path in (self.backend_path, self.frontend_path) if path is not None
        )


@dataclass(frozen=True, slots=True)
class ApplicationDefinition:
    id: str
    name: str
    runtime: RuntimeDefinition | None = None
    deployment: DeploymentDefinition | None = None
    domains: tuple[str, ...] = ()
    routes: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    type: str = 'application'
    raw_name: str | None = None
    display_name: str | None = None
    correlation_confidence: float = 0.0
    correlation_state: str = 'partial'
    route_classifications: tuple[str, ...] = ()
    discovery_source: str = ''
