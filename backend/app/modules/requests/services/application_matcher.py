from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ApplicationMatch:
    application_id: str | None
    application_name: str


@dataclass(frozen=True, slots=True)
class ApplicationRule:
    application_id: str
    application_name: str
    path_prefix: str


class ApplicationMatcher:
    def __init__(self, rules: tuple[ApplicationRule, ...]) -> None:
        self.rules = tuple(
            sorted(rules, key=lambda rule: len(rule.path_prefix), reverse=True)
        )

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> 'ApplicationMatcher':
        rules: list[ApplicationRule] = []
        for application in config.get('applications', []):
            if not isinstance(application, dict) or not application.get('enabled', True):
                continue
            application_id = application.get('id')
            application_name = application.get('name')
            matching = application.get('request_matching', {})
            prefixes = matching.get('path_prefixes', []) if isinstance(matching, dict) else []
            if not isinstance(application_id, str) or not isinstance(application_name, str):
                continue
            if not isinstance(prefixes, list):
                continue
            for prefix in prefixes:
                if isinstance(prefix, str) and prefix.startswith('/'):
                    rules.append(
                        ApplicationRule(application_id, application_name, prefix)
                    )
        return cls(tuple(rules))

    def match(self, path: str, host: str = '') -> ApplicationMatch:
        clean_path = path.split('?', 1)[0]
        candidates: list[ApplicationRule] = []
        for rule in self.rules:
            prefix = rule.path_prefix
            if clean_path == prefix or clean_path.startswith(prefix.rstrip('/') + '/'):
                candidates.append(rule)
        if candidates:
            strongest = [item for item in candidates if len(item.path_prefix) == len(candidates[0].path_prefix)]
            if len({item.application_id for item in strongest}) == 1:
                return ApplicationMatch(strongest[0].application_id, strongest[0].application_name)
        return ApplicationMatch(None, 'Não identificado')
