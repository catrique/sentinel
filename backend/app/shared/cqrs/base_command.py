from abc import ABC, abstractmethod
from collections.abc import Awaitable
from typing import Generic, TypeVar

from app.shared.cqrs.command_result import CommandResult

T = TypeVar('T')


class BaseCommand(ABC, Generic[T]):
    async def run(self) -> CommandResult[T]:
        from app.shared.cqrs.command_handler import CommandHandler

        return await CommandHandler().handle(self)

    @abstractmethod
    def is_valid(self) -> bool:
        raise NotImplementedError

    def has_permission(self) -> bool:
        return True

    @abstractmethod
    def execute(self) -> CommandResult[T] | Awaitable[CommandResult[T]]:
        raise NotImplementedError
