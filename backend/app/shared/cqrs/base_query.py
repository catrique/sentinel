from abc import ABC, abstractmethod
from collections.abc import Awaitable
from typing import Generic, TypeVar, cast

from app.shared.cqrs.cqrs_error import CqrsError
from app.shared.cqrs.error_code import ErrorCode
from app.shared.cqrs.query_result import QueryResult

T = TypeVar('T')


class BaseQuery(ABC, Generic[T]):
    async def run(self) -> T:
        from app.shared.cqrs.query_handler import QueryHandler

        result = await QueryHandler().handle(self)
        if result.error_code is not None:
            raise CqrsError(
                result.error_code,
                result.error_message or 'Não foi possível executar a consulta.',
            )
        if result.data is None:
            raise CqrsError(
                ErrorCode.INTERNAL_ERROR,
                'A consulta não retornou um resultado.',
            )
        return cast(T, result.data)

    @abstractmethod
    def is_valid(self) -> bool:
        raise NotImplementedError

    def has_permission(self) -> bool:
        return True

    @abstractmethod
    def execute(self) -> QueryResult[T] | Awaitable[QueryResult[T]]:
        raise NotImplementedError
