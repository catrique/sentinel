from app.modules.status.queries.get_status.get_status_schema import StatusResponse
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetStatusQuery(BaseQuery[StatusResponse]):
    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[StatusResponse]:
        return QueryResult(
            data=StatusResponse(message='Positivo e operando'),
            total_rows=1,
        )
