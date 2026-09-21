from dataclasses import dataclass
from typing import Generic, TypeVar

from app.shared.cqrs.error_code import ErrorCode

T = TypeVar('T')


@dataclass(slots=True)
class CommandResult(Generic[T]):
    success: bool
    rows: int = 0
    data: T | None = None
    error_code: ErrorCode | None = None
    error_message: str | None = None
