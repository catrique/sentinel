import logging
from pathlib import Path
from typing import Any

from app.modules.applications.entities.application import (
    ApplicationDefinition,
    DeploymentDefinition,
    RuntimeDefinition,
)

logger = logging.getLogger(__name__)


class ApplicationRegistry:
    def __init__(self, applications: tuple[ApplicationDefinition, ...]) -> None:
        self._applications = applications
        self._by_id = {application.id: application for application in applications}

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> 'ApplicationRegistry':
        applications: list[ApplicationDefinition] = []
        seen_ids: set[str] = set()
        for item in config.get('applications', []):
            application = cls._parse_application(item)
            if application is None:
                continue
            if application.id in seen_ids:
                logger.warning(
                    "Aplicação duplicada %s ignorada no apps.yml.", application.id
                )
                continue
            seen_ids.add(application.id)
            applications.append(application)
        return cls(tuple(applications))

    def list(self) -> tuple[ApplicationDefinition, ...]:
        return self._applications

    def get(self, application_id: str) -> ApplicationDefinition | None:
        return self._by_id.get(application_id)

    @classmethod
    def _parse_application(cls, item: Any) -> ApplicationDefinition | None:
        if not isinstance(item, dict) or not item.get('enabled', True):
            return None
        application_id = item.get('id')
        name = item.get('name')
        if not cls._valid_text(application_id) or not cls._valid_text(name):
            logger.warning("Aplicação inválida ignorada no apps.yml.")
            return None
        return ApplicationDefinition(
            id=application_id.strip(),
            name=name.strip(),
            runtime=cls._parse_runtime(item.get('runtime')),
            deployment=cls._parse_deployment(item.get('deployment')),
        )

    @classmethod
    def _parse_runtime(cls, value: Any) -> RuntimeDefinition | None:
        if not isinstance(value, dict):
            return None
        runtime_type = value.get('type')
        process_names = value.get('process_names')
        if not cls._valid_text(runtime_type) or not isinstance(process_names, list):
            return None
        names = tuple(
            name.strip() for name in process_names if cls._valid_text(name)
        )
        if not names:
            return None
        return RuntimeDefinition(type=runtime_type.strip().lower(), process_names=names)

    @classmethod
    def _parse_deployment(cls, value: Any) -> DeploymentDefinition | None:
        if not isinstance(value, dict):
            return None
        backend_path = cls._optional_path(value.get('backend_path'))
        frontend_path = cls._optional_path(value.get('frontend_path'))
        if backend_path is None and frontend_path is None:
            return None
        return DeploymentDefinition(backend_path, frontend_path)

    @classmethod
    def _optional_path(cls, value: Any) -> Path | None:
        return Path(value).expanduser() if cls._valid_text(value) else None

    @staticmethod
    def _valid_text(value: Any) -> bool:
        return isinstance(value, str) and bool(value.strip())
