from typing import Annotated

from fastapi import Depends

from app.modules.server.queries.get_server_overview.get_server_overview_schema import (
    NetworkInterfaceMetrics,
)
from app.modules.server.services.system_metrics_sampler import (
    SystemMetricsSampler,
    get_system_metrics_sampler,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.error_code import ErrorCode
from app.shared.cqrs.query_result import QueryResult


class GetNetworkInterfacesQuery(BaseQuery[list[NetworkInterfaceMetrics]]):
    def __init__(
        self,
        sampler: Annotated[SystemMetricsSampler, Depends(get_system_metrics_sampler)],
    ) -> None:
        self.sampler = sampler

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[list[NetworkInterfaceMetrics]]:
        snapshot = self.sampler.get_snapshot()
        if snapshot is None:
            return QueryResult(
                error_code=ErrorCode.TEMPORARILY_UNAVAILABLE,
                error_message='A primeira amostra de mÃ©tricas ainda estÃ¡ sendo coletada.',
            )
        return QueryResult(
            data=snapshot.network_interfaces,
            total_rows=len(snapshot.network_interfaces),
        )
