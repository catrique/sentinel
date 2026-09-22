import logging
from collections.abc import Mapping

logger = logging.getLogger(__name__)


class IgnoredRequestPaths:
    def __init__(self, prefixes: tuple[str, ...] = ()) -> None:
        self.prefixes = tuple(dict.fromkeys(prefix.rstrip('/') or '/' for prefix in prefixes))

    @classmethod
    def from_config(cls, config: Mapping) -> 'IgnoredRequestPaths':
        telemetry = config.get('telemetry', {})
        prefixes = telemetry.get('ignored_path_prefixes', []) if isinstance(telemetry, Mapping) else None
        if not isinstance(prefixes, list):
            logger.warning('telemetry.ignored_path_prefixes deve ser uma lista de paths absolutos.')
            return cls()
        valid = tuple(
            prefix.strip() for prefix in prefixes
            if isinstance(prefix, str) and prefix.strip().startswith('/')
            and not any(character in prefix for character in ('?', '#', '\\'))
        )
        if len(valid) != len(prefixes):
            logger.warning('Entradas inválidas de telemetry.ignored_path_prefixes foram desconsideradas.')
        return cls(valid)

    def matches(self, uri: str) -> bool:
        path = uri.partition('?')[0].partition('#')[0]
        return any(
            path.startswith('/') if prefix == '/' else path == prefix or path.startswith(prefix + '/')
            for prefix in self.prefixes
        )
