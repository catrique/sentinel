from typing import Annotated

from anyio import to_thread
from fastapi import Depends

from app.modules.server.collectors.filesystem_collector import (
    FilesystemCollector,
    get_filesystem_collector,
)
from app.modules.server.queries.get_filesystems.get_filesystems_schema import (
    FilesystemMetrics,
)
from app.shared.cqrs.base_query import BaseQuery
from app.shared.cqrs.query_result import QueryResult


class GetFilesystemsQuery(BaseQuery[list[FilesystemMetrics]]):
    def __init__(
        self,
        collector: Annotated[FilesystemCollector, Depends(get_filesystem_collector)],
    ) -> None:
        self.collector = collector

    def is_valid(self) -> bool:
        return True

    async def execute(self) -> QueryResult[list[FilesystemMetrics]]:
        filesystems = await to_thread.run_sync(self.collector.collect)
        return QueryResult(data=filesystems, total_rows=len(filesystems))
