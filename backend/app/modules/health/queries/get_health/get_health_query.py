from app.modules.health.queries.get_health.get_health_schema import HealthResponse
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetHealthQuery(BaseQuery[HealthResponse]):
    def is_valid(self) -> bool:
        return True

    def execute(self) -> QueryResult[HealthResponse]:
        return QueryResult(data=HealthResponse(status='ok'), total_rows=1)
