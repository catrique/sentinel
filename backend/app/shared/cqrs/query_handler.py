import inspect
import logging
from typing import TypeVar

from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.error_code import ErrorCode
from app.shared.cqrs.query_result import QueryResult

T = TypeVar('T')
logger = logging.getLogger(__name__)


class QueryHandler:
    async def handle(self, query: BaseQuery[T]) -> QueryResult[T]:
        try:
            if not query.is_valid():
                return QueryResult(
                    error_code=ErrorCode.INVALID_REQUEST,
                    error_message='Consulta inválida.',
                )
            if not query.has_permission():
                return QueryResult(
                    error_code=ErrorCode.FORBIDDEN,
                    error_message='Permissão insuficiente.',
                )

            execution = query.execute()
            if inspect.isawaitable(execution):
                return await execution
            return execution
        except Exception:
            logger.exception('Erro inesperado ao executar %s.', type(query).__name__)
            return QueryResult(
                error_code=ErrorCode.INTERNAL_ERROR,
                error_message='Erro interno ao executar a consulta.',
            )
