from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MysqlRawSample:
    status: dict[str, str | None]
    variables: dict[str, str | None]
    schemas: tuple[dict, ...] | None
    tables: tuple[dict, ...] | None
    columns: tuple[dict, ...] | None
    indexes: tuple[dict, ...] | None
    processes: tuple[dict, ...] | None
    processes_message: str
