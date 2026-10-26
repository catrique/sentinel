"""Two independent, shared MySQL snapshots; HTTP never opens a DB connection."""

import logging
import math
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

from app.core.config import Settings
from app.core.state_store import StateStore
from app.modules.database.collectors.mysql_metrics_collector import MysqlMetricsCollector
from app.modules.database.queries.database_schema import (
    DatabaseConnectionSummary, DatabaseOverviewResponse, DatabaseProcessesResponse,
    DatabaseQueryDigestDetailResponse, DatabaseQueryDigestsResponse,
    DatabaseTimeseriesResponse,
)
from app.modules.database.services.mysql_client import MysqlClient, MysqlClientError
from app.modules.database.services.mysql_process_monitor import MysqlProcessMonitor

logger = logging.getLogger(__name__)


class MysqlMetricsSampler:
    def __init__(
        self, settings: Settings, client: MysqlClient,
        collector: MysqlMetricsCollector, process_monitor: MysqlProcessMonitor,
        state_store: StateStore | None = None,
    ) -> None:
        self.enabled = settings.mysql_enabled
        self.interval_seconds = settings.mysql_sample_interval_seconds
        self.ranking_interval_seconds = settings.mysql_ranking_interval_seconds
        self.client = client
        self.collector = collector
        self.process_monitor = process_monitor
        self.state_store = state_store
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._previous_counters: dict | None = None
        self._previous_time: float | None = None
        self._history = deque(maxlen=60)
        self._processes: tuple[dict, ...] | None = None
        self._processes_message = 'Aguardando primeira amostra.'
        self._ranking: list[dict] = []
        self._ranking_state = 'disabled' if not self.enabled else 'unavailable'
        self._ranking_at: datetime | None = None
        self._ranking_limited = False
        self._ranking_issue: str | None = None
        self._overview = DatabaseOverviewResponse(
            status='unavailable' if self.enabled else 'disabled',
            message='Aguardando primeira amostra.' if self.enabled else 'Monitoramento MySQL desabilitado.',
            sampled_at=datetime.now(timezone.utc),
        )

    def start(self) -> None:
        if not self.enabled or self._threads:
            return
        self._stop.clear()
        self._threads = [
            threading.Thread(target=self._loop, args=(self.sample_once, self.interval_seconds),
                             name='mysql-summary-sampler', daemon=True),
            threading.Thread(target=self._loop, args=(self.rank_once, self.ranking_interval_seconds),
                             name='mysql-ranking-sampler', daemon=True),
        ]
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        self._stop.set()
        for thread in self._threads:
            thread.join(timeout=max(1, 2 * self.interval_seconds))
        self._threads = []

    def _loop(self, sample, interval: float) -> None:
        while not self._stop.is_set():
            try:
                sample()
            except Exception:
                logger.exception('Falha isolada na amostragem MySQL.')
            self._stop.wait(interval)

    def sample_once(self) -> None:
        if not self.enabled:
            return
        now = time.monotonic()
        try:
            process = self.process_monitor.collect()
        except Exception:
            logger.warning('Coleta do processo MySQL indisponível.', exc_info=False)
            process = None
        try:
            raw = self.client.collect()
            overview, counters, point = self.collector.build_overview(
                raw, previous_counters=self._previous_counters,
                elapsed_seconds=now - self._previous_time if self._previous_time else None,
                process=process,
            )
        except Exception as error:
            status = error.status if isinstance(error, MysqlClientError) else 'unavailable'
            message = (error.safe_message if isinstance(error, MysqlClientError)
                       else 'Falha na amostragem MySQL.')
            if not isinstance(error, MysqlClientError):
                logger.warning('Falha na amostragem MySQL: %s', type(error).__name__)
            with self._lock:
                self._overview = DatabaseOverviewResponse(
                    status=status, message=message,
                    sampled_at=datetime.now(timezone.utc), process=process,
                )
                self._processes = None
                self._previous_counters = None
                self._previous_time = None
            return
        with self._lock:
            overview.capabilities.processlist = raw.processes is not None
            overview.capabilities.statement_digest = self._ranking_state == 'available'
            self._overview = overview
            self._previous_counters, self._previous_time = counters, now
            self._processes, self._processes_message = raw.processes, raw.processes_message
            self._history.append(point)
        if self.state_store:
            try:
                self.state_store.record_metric('mysql', {
                    'queries_per_second': overview.queries.per_second,
                    'connections': overview.connections.current,
                    'cpu_percent': overview.process.cpu_percent if overview.process else None,
                    'memory_bytes': overview.process.memory_bytes if overview.process else None,
                }, overview.sampled_at)
            except Exception:
                logger.exception('Falha ao persistir agregados MySQL.')

    def rank_once(self) -> None:
        if not self.enabled:
            return
        try:
            result = self.client.collect_ranking()
        except Exception as error:
            if not isinstance(error, MysqlClientError):
                logger.warning('Falha no ranking MySQL: %s', type(error).__name__)
            result = None
        with self._lock:
            if result is None:
                self._ranking_state = 'unavailable'
                self._ranking_issue = getattr(self.client, 'last_ranking_issue', None) or 'query_failed'
                self._overview.capabilities.statement_digest = False
            else:
                self._ranking, self._ranking_limited = result
                self._ranking_at = datetime.now(timezone.utc)
                self._ranking_state = 'available'
                self._ranking_issue = None
                self._overview.capabilities.statement_digest = True

    def get_overview(self) -> DatabaseOverviewResponse:
        with self._lock:
            return self._overview.model_copy(deep=True)

    def get_timeseries(self) -> DatabaseTimeseriesResponse:
        with self._lock:
            return DatabaseTimeseriesResponse(
                status=self._overview.status, message=self._overview.message,
                items=list(self._history),
            )

    def get_processes(self, **parameters: Any) -> DatabaseProcessesResponse:
        with self._lock:
            all_items = list(self._processes or ())
            status = 'disabled' if not self.enabled else 'available' if self._processes is not None else 'unavailable'
            message = self._processes_message
        summary = DatabaseConnectionSummary(
            total=len(all_items),
            **{category: sum(item['category'] == category for item in all_items)
               for category in ('executing', 'sleep', 'daemon', 'other')},
            longest_running_seconds=max(
                (item['running_seconds'] for item in all_items
                 if item['category'] == 'executing' and item['running_seconds'] is not None),
                default=None,
            ),
        )
        for field in ('user', 'schema', 'command', 'state'):
            value = parameters.get(field)
            if value:
                key = 'database' if field == 'schema' else field
                all_items = [item for item in all_items if item.get(key) == value]
        if parameters.get('only_running'):
            all_items = [item for item in all_items if item['category'] == 'executing']
        search = (parameters.get('search') or '').casefold()
        if search:
            all_items = [item for item in all_items if search in ' '.join(
                str(item.get(key) or '') for key in ('user', 'host', 'database', 'state', 'query_preview')
            ).casefold()]
        sort = parameters.get('sort', 'running_seconds')
        descending = parameters.get('direction', 'desc') == 'desc'
        if sort in ('id', 'running_seconds'):
            all_items.sort(key=lambda item: item.get(sort) or 0, reverse=descending)
        else:
            all_items.sort(key=lambda item: str(item.get(sort) or '').casefold(),
                           reverse=descending)
        all_items.sort(key=lambda item: item.get(sort) is None)
        page, size = parameters.get('page', 1), parameters.get('page_size', 25)
        total = len(all_items)
        return DatabaseProcessesResponse(
            status=status, message=message,
            items=all_items[(page - 1) * size:page * size], summary=summary,
            page=page, page_size=size, total=total,
            total_pages=math.ceil(total / size) if total else 0,
        )

    def get_query_digests(self, **parameters: Any) -> DatabaseQueryDigestsResponse:
        with self._lock:
            ranking = list(self._ranking)
            status = self._ranking_state
            sampled_at = self._ranking_at
            limited = self._ranking_limited
            issue = self._ranking_issue
            snapshot_has_items = bool(ranking)
        if (status == 'available' and sampled_at is not None
                and (datetime.now(timezone.utc) - sampled_at).total_seconds() > self.ranking_interval_seconds * 2):
            status, issue = 'unavailable', 'stale_snapshot'
        page, size = parameters.get('page', 1), parameters.get('page_size', 25)
        search = (parameters.get('search') or '').casefold()
        schema = parameters.get('schema')
        ranking = [item for item in ranking if
                   (not search or search in item['query'].casefold())
                   and (not schema or item['schema'] == schema)
                   and (not parameters.get('errors_only') or (item['errors'] or 0) > 0)]
        transactional = [item for item in ranking if item['transactional']]
        normal = [item for item in ranking if not item['transactional']]
        field = parameters.get('sort', 'total_ms')
        def sort_key(item: dict):
            if field in ('total_ms', 'average_ms', 'max_ms'):
                return item['timing'].get(field) or 0
            if field in ('rows_examined', 'rows_sent'):
                return item['rows'].get(field.split('_', 1)[1]) or 0
            if field == 'last_seen':
                value = item.get('last_seen')
                if isinstance(value, datetime):
                    return value.timestamp()
                if isinstance(value, str):
                    try:
                        return datetime.fromisoformat(value).timestamp()
                    except ValueError:
                        return 0
                return 0
            return item.get(field) or 0
        normal.sort(key=sort_key, reverse=parameters.get('direction', 'desc') == 'desc')
        transactional.sort(key=sort_key, reverse=parameters.get('direction', 'desc') == 'desc')
        total = len(normal)
        return DatabaseQueryDigestsResponse(
            status=status,
            message=self._ranking_message(status, sampled_at, issue, snapshot_has_items),
            sampled_at=sampled_at, items=normal[(page - 1) * size:page * size],
            transactional_items=transactional[:size], coverage_limited=limited,
            page=page, page_size=size, total=total,
            total_pages=math.ceil(total / size) if total else 0,
        )

    @staticmethod
    def _ranking_message(status: str, sampled_at: datetime | None, issue: str | None, has_items: bool) -> str:
        if status == 'available':
            return ('Coleta válida concluída; nenhum digest encontrado no Performance Schema.'
                    if not has_items else 'Ranking acumulado do Performance Schema.')
        if status == 'disabled':
            return 'Monitoramento MySQL desabilitado.'
        if issue == 'stale_snapshot' and sampled_at:
            return f'Snapshot do ranking desatualizado; última coleta válida em {sampled_at.isoformat()}.'
        issue_message = {
            'schema_unsupported': 'O Performance Schema não contém as colunas necessárias para o ranking.',
            'query_failed': 'A consulta ao Performance Schema falhou; verifique permissões e diagnóstico do backend.',
            'connection_failed': 'O backend não conseguiu conectar ao MySQL durante a coleta do ranking.',
            'normalization_failed': 'A resposta do Performance Schema não pôde ser normalizada.',
        }.get(issue or '', 'Aguardando a primeira coleta do ranking SQL.')
        if sampled_at:
            return f'Última coleta falhou: {issue_message} Snapshot válido anterior: {sampled_at.isoformat()}.'
        return issue_message
    def get_query_digest_detail(self, digest: str) -> DatabaseQueryDigestDetailResponse:
        with self._lock:
            item = next((item for item in self._ranking if item['digest'] == digest), None)
            status = self._ranking_state
        return DatabaseQueryDigestDetailResponse(
            status='available' if item and status == 'available' else 'unavailable',
            message='Digest do último snapshot.' if item else 'Digest fora do ranking carregado.',
            digest=item if status == 'available' else None,
        )
