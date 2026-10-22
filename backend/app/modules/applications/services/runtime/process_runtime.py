from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

RuntimeAvailability = Literal['available', 'unavailable']
ProcessStatus = Literal['online', 'offline', 'errored', 'not_found', 'unavailable']


@dataclass(frozen=True, slots=True)
class ProcessSnapshot:
    name: str
    pid: int | None
    status: ProcessStatus
    cpu_percent: float | None
    memory_bytes: int | None
    uptime_seconds: int | None
    restart_count: int
    last_start_at: datetime | None
    manager: str = 'pm2'
    ports: tuple[int, ...] = ()
    application_candidate: bool = True
    discovery_evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RuntimeSnapshot:
    manager: str
    availability: RuntimeAvailability
    processes: tuple[ProcessSnapshot, ...]
    providers: dict[str, RuntimeAvailability] = field(default_factory=dict)


class ProcessRuntime(ABC):
    @abstractmethod
    def snapshot(self) -> RuntimeSnapshot:
        raise NotImplementedError
