import inspect
import logging
from typing import TypeVar

from app.shared.cqrs.base_command import BaseCommand
from app.shared.cqrs.command_result import CommandResult
from app.shared.cqrs.error_code import ErrorCode

T = TypeVar('T')
logger = logging.getLogger(__name__)


class CommandHandler:
    async def handle(self, command: BaseCommand[T]) -> CommandResult[T]:
        try:
            if not command.is_valid():
                return CommandResult(
                    success=False,
                    error_code=ErrorCode.INVALID_REQUEST,
                    error_message='Comando inválido.',
                )
            if not command.has_permission():
                return CommandResult(
                    success=False,
                    error_code=ErrorCode.FORBIDDEN,
                    error_message='Permissão insuficiente.',
                )

            execution = command.execute()
            if inspect.isawaitable(execution):
                return await execution
            return execution
        except Exception:
            logger.exception('Erro inesperado ao executar %s.', type(command).__name__)
            return CommandResult(
                success=False,
                error_code=ErrorCode.INTERNAL_ERROR,
                error_message='Erro interno ao executar o comando.',
            )
