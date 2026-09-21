from dataclasses import dataclass
from typing import Generic, TypeVar

from app.shared.cqrs.error_code import ErrorCode

T = TypeVar('T')


@dataclass(slots=True)
class QueryResult(Generic[T]):
    data: T | None = None
    total_rows: int = 0
    error_code: ErrorCode | None = None
    error_message: str | None = None
