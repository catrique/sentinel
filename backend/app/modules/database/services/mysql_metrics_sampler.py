import logging
import threading
import time
from collections import deque
from datetime import datetime, timezone

from app.core.config import Settings
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.queries.database_schema import (
    DatabaseOverviewResponse,
    DatabaseProcessesResponse,
    DatabaseSchemasResponse,
    DatabaseTablesResponse,
    DatabaseTimeseriesResponse,
    MysqlBufferPoolMetrics,
    MysqlConnectionMetrics,
    MysqlNetworkMetrics,
    MysqlProcessMetrics,
    MysqlQueryMetrics,
    MysqlServerMetrics,
)
from app.modules.database.services.mysql_client import MysqlClient, MysqlClientError
from app.modules.database.services.mysql_process_monitor import MysqlProcessMonitor
from app.modules.database.services.mysql_diagnostics import MysqlDiagnostics

logger = logging.getLogger(__name__)
CATALOG_INTERVAL_SECONDS = 30.0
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
            self._record_failure('unavailable', 'Não foi possível coletar as métricas MySQL.', process)
            return
        self._diagnostics.succeeded(operation)
        if overview.status == 'unavailable':
            self._diagnostics.failed('basic_metrics', ValueError('No valid basic metrics'))
        else:
            self._diagnostics.succeeded('basic_metrics')

        with self._lock:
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

    def _record_failure(self, status: str, message: str, process: MysqlProcessMetrics | None = None) -> None:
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

    def get_schemas(self) -> DatabaseSchemasResponse:
        with self._lock:
            status, message = self._section_state(self._schemas, 'Catálogo de bancos')
            return DatabaseSchemasResponse(
                status=status, message=message, items=list(self._schemas or ())
            )

    def get_tables(self, schema: str | None, limit: int) -> DatabaseTablesResponse:
        with self._lock:
            status, message = self._section_state(self._tables, 'Catálogo de tabelas')
            items = self._tables or ()
            if schema is not None:
                items = tuple(item for item in items if item['schema'] == schema)
            return DatabaseTablesResponse(
                status=status, message=message, items=list(items[:limit])
            )

    def get_processes(self) -> DatabaseProcessesResponse:
        with self._lock:
            if not self._enabled:
                return DatabaseProcessesResponse(
                    status='disabled',
                    message='Monitoramento do MySQL não configurado.',
                    items=[],
                )
            return DatabaseProcessesResponse(
                status='available' if self._processes is not None else 'unavailable',
                message=self._processes_message,
                items=list(self._processes or ()),
            )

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

    def _section_state(self, value, label: str):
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
            status=status,
            message=message,
            sampled_at=datetime.now(timezone.utc),
            server=MysqlServerMetrics(version=None, uptime_seconds=None),
            connections=MysqlConnectionMetrics(),
            queries=MysqlQueryMetrics(),
            network=MysqlNetworkMetrics(),
            buffer_pool=MysqlBufferPoolMetrics(),
            process=None,
        )
