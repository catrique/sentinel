from typing import Annotated

from anyio import to_thread
from fastapi import Depends, Query

from app.modules.applications.queries.application_schema import ApplicationRankingResponse
from app.modules.applications.services.application_monitoring import ApplicationMonitoringService
from app.modules.applications.services.dependencies import get_application_monitoring_service
from app.modules.applications.services.usage_ranking import rank_usage
from app.modules.requests.services.nginx_log_sampler import source_set_id
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetApplicationRankingQuery(BaseQuery[ApplicationRankingResponse]):
    def __init__(
        self,
        service: Annotated[ApplicationMonitoringService, Depends(get_application_monitoring_service)],
        limit: Annotated[int, Query(ge=1, le=100)] = 10,
    ) -> None:
        self.service = service
        self.limit = limit

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[ApplicationRankingResponse]:
        applications = await to_thread.run_sync(self.service.list_applications)
        store = self.service.state_store
        usage = store.usage_by_application(7) if store else {}
        repository = self.service.requests_repository
        snapshot = repository.current() if hasattr(repository, 'current') else repository.refresh()
        coverage = store.telemetry_observation_coverage(7, source_set=source_set_id(snapshot)) if store else {'coverage_ratio': 0, 'sufficient': False}
        source_active = snapshot.state in {'available', 'empty'}
        ranked = rank_usage(list(self.service.registry.list()), usage, coverage, source_active, 'reach', self.limit,
                            historically_observed_ids={item['application_id'] for item in store.application_totals(90)}
                            if store else set())
        by_id = {item.id: item.model_copy(update={
            'reach_estimate_7d': usage.get(item.id, {}).get('reach_estimate'),
            'active_days_7d': usage.get(item.id, {}).get('active_days'),
            'relevant_requests_7d': usage.get(item.id, {}).get('requests'),
        }) for item in applications}
        mapped = lambda key: [by_id[row['application_id']] for row in ranked[key] if row['application_id'] in by_id]
        status = (
            applications[0].request_telemetry_status if applications else
            self.service._request_telemetry_status(snapshot)
        )
        return QueryResult(data=ApplicationRankingResponse(
            telemetry_status=status,
            most_used=mapped('most_used'),
            least_used=mapped('least_used'),
            no_use_observed=mapped('no_use_observed'),
            insufficient_data=mapped('insufficient_data'),
            ranking_basis=ranked['sort_by'],
            coverage_ratio=coverage['coverage_ratio'],
        ), total_rows=len(applications))
