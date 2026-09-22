from datetime import datetime, timezone
import math
from typing import Mapping

from app.modules.database.entities.mysql_sample import MysqlRawSample
from app.modules.database.services.mysql_diagnostics import MysqlDiagnostics
from app.modules.database.services.mysql_values import optional_integer, optional_text
from app.modules.database.queries.database_schema import (
    DatabaseOverviewResponse,
    DatabaseTimeseriesPoint,
    MysqlBufferPoolMetrics,
    MysqlConnectionMetrics,
    MysqlNetworkMetrics,
    MysqlProcessMetrics,
    MysqlQueryMetrics,
    MysqlServerMetrics,
)

RATE_COUNTERS = (
    'Questions',
    'Queries',
    'Com_select',
    'Com_insert',
    'Com_update',
    'Com_delete',
    'Bytes_received',
    'Bytes_sent',
)


class MysqlMetricsCollector:
    def __init__(self) -> None:
        self._diagnostics = MysqlDiagnostics()

    def build_overview(
        self,
        raw: MysqlRawSample,
        *,
        previous_counters: Mapping[str, int | None] | None,
        elapsed_seconds: float | None,
        process: MysqlProcessMetrics | None,
    ) -> tuple[DatabaseOverviewResponse, dict[str, int | None], DatabaseTimeseriesPoint]:
        sampled_at = datetime.now(timezone.utc)
        counters = {name: self._optional_integer(raw.status.get(name)) for name in RATE_COUNTERS}
        rates = {
            name: self.counter_rate(
                counters[name],
                previous_counters.get(name) if previous_counters else None,
                elapsed_seconds,
            )
            for name in RATE_COUNTERS
        }
        queries_per_second = (
            rates['Questions']
            if counters['Questions'] is not None
            else rates['Queries']
        )
        current = self._optional_integer(raw.status.get('Threads_connected'))
        running = self._optional_integer(raw.status.get('Threads_running'))
        maximum = self._optional_integer(raw.variables.get('max_connections'))
        version = optional_text(raw.variables.get('version')) or None
        basic_available = version is not None or maximum is not None or any(
            self._optional_integer(value) is not None for value in raw.status.values()
        )
        try:
            buffer_pool = self._buffer_pool(raw)
            self._diagnostics.succeeded('innodb')
        except Exception as error:
            self._diagnostics.failed('innodb', error)
            buffer_pool = MysqlBufferPoolMetrics()
        overview = DatabaseOverviewResponse(
            status='online' if basic_available else 'unavailable',
            message=(
                'Monitoramento MySQL operando.'
                if basic_available
                else 'Não foi possível coletar as métricas MySQL.'
            ),
            sampled_at=sampled_at,
            server=MysqlServerMetrics(
                version=version,
                uptime_seconds=self._optional_integer(raw.status.get('Uptime')),
            ),
            connections=MysqlConnectionMetrics(
                current=current,
                running=running,
                max=maximum,
                usage_percent=self.connection_usage_percent(current, maximum),
                aborted=self._optional_integer(raw.status.get('Aborted_connects')),
            ),
            queries=MysqlQueryMetrics(
                per_second=queries_per_second,
                selects_per_second=rates['Com_select'],
                inserts_per_second=rates['Com_insert'],
                updates_per_second=rates['Com_update'],
                deletes_per_second=rates['Com_delete'],
                slow_queries_total=self._optional_integer(raw.status.get('Slow_queries')),
            ),
            network=MysqlNetworkMetrics(
                received_bytes_per_second=rates['Bytes_received'],
                sent_bytes_per_second=rates['Bytes_sent'],
            ),
            buffer_pool=buffer_pool,
            process=process,
        )
        point = DatabaseTimeseriesPoint(
            timestamp=sampled_at,
            queries_per_second=queries_per_second,
            connections=current,
            running_connections=running,
            cpu_percent=process.cpu_percent if process else None,
            memory_bytes=process.memory_bytes if process else None,
        )
        return overview, counters, point

    @staticmethod
    def counter_rate(
        current: int | None, previous: int | None, elapsed_seconds: float | None
    ) -> float | None:
        if current is None or previous is None or elapsed_seconds is None or not math.isfinite(elapsed_seconds) or elapsed_seconds <= 0:
            return None
        if current < previous:
            return None
        return round((current - previous) / elapsed_seconds, 2)

    @staticmethod
    def connection_usage_percent(current: int | None, maximum: int | None) -> float | None:
        if current is None or maximum is None or maximum <= 0:
            return None
        return round(min(100.0, max(0.0, current / maximum * 100)), 2)

    def _buffer_pool(self, raw: MysqlRawSample) -> MysqlBufferPoolMetrics:
        page_size = self._optional_integer(raw.variables.get('innodb_page_size'))
        if not page_size:
            page_size = self._optional_integer(raw.status.get('Innodb_page_size'))
        total_pages = self._optional_integer(raw.status.get('Innodb_buffer_pool_pages_total'))
        data_pages = self._optional_integer(raw.status.get('Innodb_buffer_pool_pages_data'))
        dirty_pages = self._optional_integer(raw.status.get('Innodb_buffer_pool_pages_dirty'))
        free_pages = self._optional_integer(raw.status.get('Innodb_buffer_pool_pages_free'))
        total = total_pages * page_size if total_pages is not None and page_size else None
        free = free_pages * page_size if free_pages is not None and page_size else None
        used = total - free if total is not None and free is not None else None
        if used is not None and used < 0:
            self._diagnostics.failed('innodb.consistency', ValueError('Inconsistent buffer pool counters'))
        else:
            self._diagnostics.succeeded('innodb.consistency')
        return MysqlBufferPoolMetrics(
            total_bytes=total,
            data_bytes=data_pages * page_size if data_pages is not None and page_size else None,
            dirty_bytes=dirty_pages * page_size if dirty_pages is not None and page_size else None,
            free_bytes=free,
            usage_percent=(
                round(used / total * 100, 2)
                if used is not None and used >= 0 and total is not None and total > 0
                else None
            ),
        )

    @staticmethod
    def _optional_integer(value: object) -> int | None:
        return optional_integer(value)
