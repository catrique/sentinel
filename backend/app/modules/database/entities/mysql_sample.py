from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MysqlRawSample:
    status: dict[str, str | None]
    variables: dict[str, str | None]
    processes: tuple[dict, ...] | None
    processes_message: str
