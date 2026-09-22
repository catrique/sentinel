from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MysqlRawSample:
    status: dict[str, str]
    variables: dict[str, str]
    schemas: tuple[dict, ...] | None
    tables: tuple[dict, ...] | None
    processes: tuple[dict, ...] | None
    processes_message: str
