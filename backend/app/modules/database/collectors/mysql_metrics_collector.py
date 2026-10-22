from datetime import datetime, timezone

from app.modules.database.entities.mysql_sample import MysqlRawSample
from app.modules.database.queries.database_schema import (
    DatabaseOverviewResponse, DatabaseTimeseriesPoint, MysqlConnectionMetrics,
    MysqlNetworkMetrics, MysqlProcessMetrics, MysqlQueryMetrics, MysqlServerMetrics,
)
from app.modules.database.services.mysql_values import optional_integer, optional_text

RATE_COUNTERS = ('Questions', 'Queries', 'Com_select', 'Com_insert', 'Com_update',
                 'Com_delete', 'Bytes_received', 'Bytes_sent')


class MysqlMetricsCollector:
    def build_overview(
        self, raw: MysqlRawSample, *, previous_counters: dict[str, int | None] | None,
        elapsed_seconds: float | None, process: MysqlProcessMetrics | None,
    ) -> tuple[DatabaseOverviewResponse, dict[str, int | None], DatabaseTimeseriesPoint]:
        now = datetime.now(timezone.utc)
        counters = {name: optional_integer(raw.status.get(name)) for name in RATE_COUNTERS}
        rates = {
            name: self.counter_rate(
                counters[name], previous_counters.get(name) if previous_counters else None,
                elapsed_seconds,
            ) for name in RATE_COUNTERS
        }
        current = optional_integer(raw.status.get('Threads_connected'))
        running = optional_integer(raw.status.get('Threads_running'))
        maximum = optional_integer(raw.variables.get('max_connections'))
        version = optional_text(raw.variables.get('version'))
        available = bool(version or current is not None or maximum is not None)
        status = ('unavailable' if not available else
                  'degraded' if not raw.status or not raw.variables else 'online')
        overview = DatabaseOverviewResponse(
            status=status,
            message=('Monitoramento MySQL operando.' if status == 'online' else
                     'Métricas MySQL parciais.' if status == 'degraded' else
                     'Métricas MySQL indisponíveis.'),
            sampled_at=now,
            server=MysqlServerMetrics(
                version=version, uptime_seconds=optional_integer(raw.status.get('Uptime'))
            ),
            connections=MysqlConnectionMetrics(
                current=current, running=running, max=maximum,
                usage_percent=round(current / maximum * 100, 2) if current is not None and maximum else None,
                aborted=optional_integer(raw.status.get('Aborted_connects')),
            ),
            queries=MysqlQueryMetrics(
                per_second=rates['Questions'] if counters['Questions'] is not None else rates['Queries'],
                selects_per_second=rates['Com_select'],
                inserts_per_second=rates['Com_insert'],
                updates_per_second=rates['Com_update'],
                deletes_per_second=rates['Com_delete'],
                slow_queries_total=optional_integer(raw.status.get('Slow_queries')),
            ),
            network=MysqlNetworkMetrics(
                received_bytes_per_second=rates['Bytes_received'],
                sent_bytes_per_second=rates['Bytes_sent'],
            ),
            process=process,
        )
        point = DatabaseTimeseriesPoint(
            timestamp=now, queries_per_second=overview.queries.per_second,
            connections=current, running_connections=running,
            cpu_percent=process.cpu_percent if process else None,
            memory_bytes=process.memory_bytes if process else None,
        )
        return overview, counters, point

    @staticmethod
    def counter_rate(current: int | None, previous: int | None, elapsed: float | None) -> float | None:
        if current is None or previous is None or elapsed is None or elapsed <= 0 or current < previous:
            return None
        return round((current - previous) / elapsed, 2)
