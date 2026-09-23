import logging
import math
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

from app.core.config import Settings
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.queries.database_schema import (
    DatabaseConnectionSummary,
    DatabaseOverviewResponse,
    DatabaseProcessesResponse,
    DatabaseQueryDigestsResponse,
    DatabaseSchemasResponse,
    DatabaseTableActivityResponse,
    DatabaseTablesResponse,
    DatabaseTimeseriesResponse,
    MysqlBufferPoolMetrics,
    MysqlCapabilities,
    MysqlConnectionMetrics,
    MysqlNetworkMetrics,
    MysqlProcessMetrics,
    MysqlQueryMetrics,
    MysqlServerMetrics,
)
from app.modules.database.services.mysql_client import MysqlClient, MysqlClientError
from app.modules.database.services.mysql_diagnostics import MysqlDiagnostics
from app.modules.database.services.mysql_process_monitor import MysqlProcessMonitor

logger = logging.getLogger(__name__)
CATALOG_INTERVAL_SECONDS = 30.0
INSIGHTS_CACHE_SECONDS = 20.0
HISTORY_SIZE = 60


class MysqlMetricsSampler:
    def __init__(
        self,
        settings: Settings,
        client: MysqlClient,
        collector: MysqlMetricsCollector,
        process_monitor: MysqlProcessMonitor,
    ) -> None:
        self._enabled = settings.mysql_enabled
        self._interval_seconds = settings.mysql_sample_interval_seconds
        self._client = client
        self._collector = collector
        self._process_monitor = process_monitor
        self._diagnostics = MysqlDiagnostics()
        self._lock = threading.Lock()
        self._insights_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._history = deque(maxlen=HISTORY_SIZE)
        self._previous_counters: dict[str, int | None] | None = None
        self._previous_sample_time: float | None = None
        self._last_catalog_time: float | None = None
        self._schemas: tuple[dict, ...] | None = None
        self._tables: tuple[dict, ...] | None = None
        self._processes: tuple[dict, ...] | None = None
        self._processes_message = 'Aguardando primeira amostra.'
        self._insights_cache: dict[tuple, tuple[float, Any]] = {}
        status = 'disabled' if not self._enabled else 'unavailable'
        message = (
            'Monitoramento do MySQL não configurado.'
            if not self._enabled
            else 'Aguardando primeira amostra do MySQL.'
        )
        self._overview = self._empty_overview(status, message)

    def start(self) -> None:
        if not self._enabled or (self._thread is not None and self._thread.is_alive()):
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name='mysql-metrics-sampler', daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=max(1.0, self._interval_seconds * 2))
            if thread.is_alive():
                logger.warning('O sampler MySQL não encerrou dentro do prazo.')
                return
        self._thread = None

    def sample_once(self) -> None:
        if not self._enabled:
            return
        now = time.monotonic()
        include_catalog = (
            self._last_catalog_time is None
            or now - self._last_catalog_time >= CATALOG_INTERVAL_SECONDS
        )
        try:
            process = self._process_monitor.collect()
            self._diagnostics.succeeded('process.metrics')
        except Exception as error:
            self._diagnostics.failed('process.metrics', error)
            process = None
        operation = 'client.collect'
        try:
            raw = self._client.collect(include_catalog=include_catalog)
            self._diagnostics.succeeded(operation)
            operation = 'collector.overview'
            elapsed = (
                now - self._previous_sample_time
                if self._previous_sample_time is not None
                else None
            )
            overview, counters, point = self._collector.build_overview(
                raw,
                previous_counters=self._previous_counters,
                elapsed_seconds=elapsed,
                process=process,
            )
        except MysqlClientError as error:
            self._record_failure(error.status, error.safe_message, process)
            return
        except Exception as error:
            self._diagnostics.failed(operation, error)
            self._record_failure(
                'unavailable', 'Não foi possível coletar as métricas MySQL.', process
            )
            return
        self._diagnostics.succeeded(operation)
        if overview.status == 'unavailable':
            self._diagnostics.failed('basic_metrics', ValueError('No valid basic metrics'))
        else:
            self._diagnostics.succeeded('basic_metrics')

        with self._lock:
            overview.capabilities = self._overview.capabilities.model_copy(deep=True)
            overview.capabilities.processlist = raw.processes is not None
            if self._overview.status != overview.status:
                logger.info('MySQL monitoring status=%s', overview.status)
            self._overview = overview
            self._history.append(point)
            self._previous_counters = counters
            self._previous_sample_time = now
            self._processes = raw.processes
            self._processes_message = raw.processes_message
            if include_catalog:
                self._last_catalog_time = now
                self._schemas = raw.schemas
                self._tables = raw.tables
                self._overview.capabilities.catalog_visibility = bool(
                    raw.schemas or raw.tables
                )

    def _record_failure(
        self, status: str, message: str, process: MysqlProcessMetrics | None = None
    ) -> None:
        with self._lock:
            if self._overview.status != status:
                logger.info('MySQL monitoring status=%s', status)
            self._overview = self._empty_overview(status, message)
            self._overview.process = process
            self._schemas = self._tables = self._processes = None
            self._processes_message = message
            self._last_catalog_time = None
            self._previous_counters = None
            self._previous_sample_time = None
            self._insights_cache.clear()

    def get_overview(self) -> DatabaseOverviewResponse:
        with self._lock:
            return self._overview.model_copy(deep=True)

    def get_timeseries(self) -> DatabaseTimeseriesResponse:
        with self._lock:
            return DatabaseTimeseriesResponse(
                status=self._overview.status,
                message=self._overview.message,
                items=list(self._history),
            )

    def get_schemas(
        self,
        search: str | None = None,
        sort: str = 'total_bytes',
        direction: str = 'desc',
        page: int = 1,
        page_size: int = 25,
    ) -> DatabaseSchemasResponse:
        with self._lock:
            status, message = self._section_state(self._schemas, 'Catálogo de bancos')
            items = list(self._schemas or ())
            monitored_total = sum(
                item.get('total_bytes') or item.get('size_bytes') or 0 for item in items
            )
            items = [
                {
                    **item,
                    'relative_percent': (
                        round(
                            (item.get('total_bytes') or item.get('size_bytes') or 0)
                            / monitored_total * 100,
                            2,
                        )
                        if monitored_total > 0 else None
                    ),
                }
                for item in items
                if not search
                or search.casefold() in str(item.get('schema', '')).casefold()
            ]
            items = self._sort_items(items, sort, direction)
            total = len(items)
            return DatabaseSchemasResponse(
                status=status, message=message,
                items=self._page(items, page, page_size),
                page=page, page_size=page_size, total=total,
                total_pages=self._total_pages(total, page_size),
            )

    def get_tables(
        self,
        schema: str | None = None,
        limit: int = 25,
        *,
        search: str | None = None,
        engine: str | None = None,
        minimum_bytes: int | None = None,
        sort: str = 'total_bytes',
        direction: str = 'desc',
        page: int = 1,
    ) -> DatabaseTablesResponse:
        with self._lock:
            status, message = self._section_state(self._tables, 'Catálogo de tabelas')
            items = [
                item for item in (self._tables or ())
                if (not schema or item['schema'] == schema)
                and (not search or search.casefold() in item['table'].casefold())
                and (not engine or (item.get('engine') or '').casefold() == engine.casefold())
                and (minimum_bytes is None or (item.get('total_bytes') or 0) > minimum_bytes)
            ]
            items = self._sort_items(items, sort, direction)
            total = len(items)
            return DatabaseTablesResponse(
                status=status, message=message,
                items=self._page(items, page, limit),
                page=page, page_size=limit, total=total,
                total_pages=self._total_pages(total, limit),
            )

    def get_processes(
        self,
        *,
        search: str | None = None,
        user: str | None = None,
        schema: str | None = None,
        command: str | None = None,
        state: str | None = None,
        only_running: bool = False,
        sort: str = 'running_seconds',
        direction: str = 'desc',
        page: int = 1,
        page_size: int = 25,
    ) -> DatabaseProcessesResponse:
        with self._lock:
            if not self._enabled:
                return DatabaseProcessesResponse(
                    status='disabled', message='Monitoramento do MySQL não configurado.',
                    items=[], page=page, page_size=page_size,
                )
            all_items = list(self._processes or ())
            counts = {
                category: sum(item.get('category') == category for item in all_items)
                for category in ('executing', 'sleep', 'daemon', 'other')
            }
            running_times = [
                item.get('running_seconds') for item in all_items
                if item.get('category') == 'executing'
                and item.get('running_seconds') is not None
            ]
            summary = DatabaseConnectionSummary(
                total=len(all_items),
                longest_running_seconds=max(running_times) if running_times else None,
                **counts,
            )
            items = [
                item for item in all_items
                if (not search or search.casefold() in ' '.join(
                    str(item.get(field) or '')
                    for field in ('user', 'host', 'database', 'state', 'query_preview')
                ).casefold())
                and (not user or item.get('user') == user)
                and (not schema or item.get('database') == schema)
                and (not command or item.get('command') == command)
                and (not state or item.get('state') == state)
                and (not only_running or item.get('category') == 'executing')
            ]
            items = self._sort_items(items, sort, direction)
            total = len(items)
            return DatabaseProcessesResponse(
                status='available' if self._processes is not None else 'unavailable',
                message=self._processes_message,
                items=self._page(items, page, page_size), summary=summary,
                page=page, page_size=page_size, total=total,
                total_pages=self._total_pages(total, page_size),
            )

    def get_query_digests(self, **parameters: Any) -> DatabaseQueryDigestsResponse:
        page, page_size = parameters['page'], parameters['page_size']
        if not self._enabled:
            return DatabaseQueryDigestsResponse(
                status='disabled', message='Monitoramento do MySQL não configurado.',
                items=[], page=page, page_size=page_size,
            )
        key = ('digests', *parameters.values())
        cached = self._cached_insight(key)
        if cached is not None:
            return cached
        with self._insights_lock:
            cached = self._cached_insight(key)
            if cached is not None:
                return cached
            result = self._client.collect_query_digests(**parameters)
            if result is None:
                response = DatabaseQueryDigestsResponse(
                    status='unavailable',
                    message='Estatísticas de queries indisponíveis por permissão/configuração.',
                    items=[], page=page, page_size=page_size,
                )
            else:
                items, total = result
                response = DatabaseQueryDigestsResponse(
                    status='available',
                    message='Digests normalizados acumulados desde o início/reset do Performance Schema.',
                    items=list(items), page=page, page_size=page_size, total=total,
                    total_pages=self._total_pages(total, page_size),
                )
            self._store_insight(key, response)
            with self._lock:
                self._overview.capabilities.statement_digest = response.status == 'available'
            return response.model_copy(deep=True)

    def get_table_activity(self, **parameters: Any) -> DatabaseTableActivityResponse:
        page, page_size = parameters['page'], parameters['page_size']
        if not self._enabled:
            return DatabaseTableActivityResponse(
                status='disabled', message='Monitoramento do MySQL não configurado.',
                items=[], page=page, page_size=page_size,
            )
        key = ('table-activity', *parameters.values())
        cached = self._cached_insight(key)
        if cached is not None:
            return cached
        with self._insights_lock:
            cached = self._cached_insight(key)
            if cached is not None:
                return cached
            result = self._client.collect_table_activity(**parameters)
            if result is None:
                response = DatabaseTableActivityResponse(
                    status='unavailable',
                    message='Atividade por tabela indisponível por permissão/configuração.',
                    items=[], page=page, page_size=page_size,
                )
            else:
                items, total = result
                response = DatabaseTableActivityResponse(
                    status='available',
                    message='Contadores acumulados desde o início/reset do Performance Schema.',
                    items=list(items), page=page, page_size=page_size, total=total,
                    total_pages=self._total_pages(total, page_size),
                )
            self._store_insight(key, response)
            with self._lock:
                self._overview.capabilities.table_io_stats = response.status == 'available'
            return response.model_copy(deep=True)

    def _cached_insight(self, key: tuple) -> Any | None:
        cached = self._insights_cache.get(key)
        if cached is None or time.monotonic() - cached[0] >= INSIGHTS_CACHE_SECONDS:
            return None
        return cached[1].model_copy(deep=True)

    def _store_insight(self, key: tuple, response: Any) -> None:
        self._insights_cache[key] = (time.monotonic(), response.model_copy(deep=True))

    @staticmethod
    def _sort_items(items: list[dict], field: str, direction: str) -> list[dict]:
        present = [item for item in items if item.get(field) is not None]
        missing = [item for item in items if item.get(field) is None]
        def key(item: dict):
            value = item.get(field)
            return value.casefold() if isinstance(value, str) else value
        present.sort(key=key, reverse=direction == 'desc')
        return present + missing

    @staticmethod
    def _page(items: list[dict], page: int, page_size: int) -> list[dict]:
        start = (page - 1) * page_size
        return items[start:start + page_size]

    @staticmethod
    def _total_pages(total: int, page_size: int) -> int:
        return math.ceil(total / page_size) if total else 0

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.sample_once()
                self._diagnostics.succeeded('sampler')
            except Exception as error:
                self._diagnostics.failed('sampler', error)
                self._record_failure('unavailable', 'Não foi possível coletar as métricas MySQL.')
            if self._stop_event.wait(self._interval_seconds):
                return

    def _section_state(self, value: Any, label: str):
        if not self._enabled:
            return 'disabled', 'Monitoramento do MySQL não configurado.'
        if self._overview.status != 'online':
            return 'unavailable', self._overview.message
        if value is None:
            return 'unavailable', f'{label} indisponível por permissão ou suporte do servidor.'
        if not value:
            return 'unavailable', f'{label} sem objetos visíveis; não é possível afirmar que esteja vazio.'
        return 'available', f'{label} restrito aos objetos visíveis ao usuário de monitoramento.'

    @staticmethod
    def _empty_overview(status: str, message: str) -> DatabaseOverviewResponse:
        return DatabaseOverviewResponse(
            status=status, message=message, sampled_at=datetime.now(timezone.utc),
            server=MysqlServerMetrics(version=None, uptime_seconds=None),
            connections=MysqlConnectionMetrics(), queries=MysqlQueryMetrics(),
            network=MysqlNetworkMetrics(), buffer_pool=MysqlBufferPoolMetrics(),
            process=None, capabilities=MysqlCapabilities(),
        )
