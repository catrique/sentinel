"""Read only MySQL status, connections and bounded Performance Schema ranking."""

import logging
import re
from datetime import datetime, timezone
from typing import Any

import pymysql
from pymysql.cursors import DictCursor
import sqlglot
from sqlglot import exp

from app.core.config import Settings
from app.modules.database.entities.mysql_sample import MysqlRawSample
from app.modules.database.services.mysql_diagnostics import MysqlDiagnostics
from app.modules.database.services.mysql_values import normalized_row, optional_integer, optional_text

logger = logging.getLogger(__name__)
_SQL_PARSER_ISSUES: set[str] = set()

STATUS_NAMES = (
    'Uptime', 'Threads_connected', 'Threads_running', 'Aborted_connects',
    'Questions', 'Queries', 'Com_select', 'Com_insert', 'Com_update', 'Com_delete',
    'Slow_queries', 'Bytes_received', 'Bytes_sent',
)
VARIABLE_NAMES = ('version', 'max_connections')
INTERNAL_SCHEMAS = ('information_schema', 'performance_schema', 'mysql', 'sys')
SENSITIVE_SQL = re.compile(
    r'\b(?:SET\s+PASSWORD|IDENTIFIED\s+BY|CREATE\s+USER|ALTER\s+USER)\b', re.I
)
SQL_PRIVATE_TOKENS = re.compile(
    r"'(?:''|\\.|[^'\\])*(?:'|\Z)|\"(?:\"\"|\\.|[^\"\\])*(?:\"|\Z)"
    r'|/\*.*?(?:\*/|\Z)|--[^\r\n]*|#[^\r\n]*', re.S,
)
NUMBER_LITERAL = re.compile(r'(?<![\w.])(?:0x[0-9a-f]+|\d+(?:\.\d+)?(?:e[+-]?\d+)?)(?![\w.])', re.I)
CONNECTION_ERRORS = {1040, 1927, 2002, 2003, 2006, 2013, 2055, 4031}
RANKING_LIMIT = 500
RANKING_ORDER_COLUMNS = {
    'total_ms': 'SUM_TIMER_WAIT',
    'average_ms': 'AVG_TIMER_WAIT',
    'executions': 'COUNT_STAR',
}


class MysqlClientError(Exception):
    def __init__(self, status: str, safe_message: str) -> None:
        super().__init__(safe_message)
        self.status = status
        self.safe_message = safe_message


class MysqlClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._diagnostics = MysqlDiagnostics()
        self.last_ranking_issue: str | None = None

    def _connection(self):
        settings = self._settings
        try:
            return pymysql.connect(
                host=settings.mysql_host, port=settings.mysql_port,
                user=settings.mysql_user,
                password=settings.mysql_password.get_secret_value(),
                connect_timeout=settings.mysql_connect_timeout,
                read_timeout=settings.mysql_connect_timeout,
                write_timeout=settings.mysql_connect_timeout,
                autocommit=True, charset='utf8mb4', cursorclass=DictCursor,
                init_command="SET time_zone = '+00:00'",
            )
        except Exception as error:
            self._diagnostics.failed('connection', error)
            code = error.args[0] if error.args and type(error.args[0]) is int else None
            if code in {1044, 1045, 1698}:
                raise MysqlClientError('unavailable', 'Autenticação ou permissão MySQL recusada.') from None
            if isinstance(error, (OSError, pymysql.err.InterfaceError)) or code in CONNECTION_ERRORS:
                raise MysqlClientError('offline', 'Servidor MySQL inacessível.') from None
            raise MysqlClientError('unavailable', 'Coleta MySQL indisponível.') from None

    def _fetch(self, cursor, sql: str, parameters: tuple = (), operation: str = '') -> tuple[dict, ...] | None:
        try:
            cursor.execute(sql, parameters)
            rows = tuple(normalized_row(row, cursor.description) for row in cursor.fetchall())
            self._diagnostics.succeeded(operation)
            return rows
        except Exception as error:
            self._diagnostics.failed(operation, error)
            code = error.args[0] if error.args and type(error.args[0]) is int else None
            if isinstance(error, (OSError, pymysql.err.InterfaceError)) or code in CONNECTION_ERRORS:
                raise MysqlClientError('offline', 'Conexão MySQL interrompida.') from None
            return None

    def collect(self) -> MysqlRawSample:
        try:
            with self._connection() as connection, connection.cursor() as cursor:
                status_rows = self._fetch(
                    cursor,
                    'SHOW GLOBAL STATUS WHERE Variable_name IN (' + ','.join(['%s'] * len(STATUS_NAMES)) + ')',
                    STATUS_NAMES, 'global_status',
                )
                variable_rows = self._fetch(
                    cursor,
                    'SHOW GLOBAL VARIABLES WHERE Variable_name IN (' + ','.join(['%s'] * len(VARIABLE_NAMES)) + ')',
                    VARIABLE_NAMES, 'global_variables',
                )
                process_rows = self._fetch(cursor, 'SHOW FULL PROCESSLIST', operation='processlist')
                processes = None if process_rows is None else tuple(
                    self._normalize_process(row) for row in process_rows
                    if not str(row.get('info') or '').upper().startswith('SHOW FULL PROCESSLIST')
                )
                return MysqlRawSample(
                    status=self._name_value(status_rows, STATUS_NAMES),
                    variables=self._name_value(variable_rows, VARIABLE_NAMES),
                    processes=processes,
                    processes_message=(
                        'Conexões visíveis ao usuário de monitoramento.'
                        if processes is not None else 'Process list indisponível por permissão.'
                    ),
                )
        except MysqlClientError:
            raise
        except Exception as error:
            self._diagnostics.failed('collect', error)
            raise MysqlClientError('unavailable', 'Coleta MySQL indisponível.') from None

    @staticmethod
    def _name_value(rows: tuple[dict, ...] | None, names: tuple[str, ...]) -> dict[str, str | None]:
        canonical = {name.casefold(): name for name in names}
        result = {}
        for row in rows or ():
            name = optional_text(row.get('variable_name'))
            if name and name.casefold() in canonical:
                result[canonical[name.casefold()]] = optional_text(row.get('value'))
        return result

    @classmethod
    def _normalize_process(cls, row: dict) -> dict:
        command = optional_text(row.get('command')) or ''
        query = optional_text(row.get('info'))
        category = cls.classify_process(command, query)
        return {
            'id': optional_integer(row.get('id')) or 0,
            'user': optional_text(row.get('user')) or '',
            'host': optional_text(row.get('host')) or '',
            'database': optional_text(row.get('db')),
            'command': command,
            'running_seconds': optional_integer(row.get('time')),
            'state': optional_text(row.get('state')),
            'query_preview': cls.sanitize_query(query),
            'category': category,
        }

    @staticmethod
    def classify_process(command: str, query: Any) -> str:
        if command.casefold() == 'sleep':
            return 'sleep'
        if command.casefold() == 'daemon':
            return 'daemon'
        if command.casefold() in ('query', 'execute') or (isinstance(query, str) and query.strip()):
            return 'executing'
        return 'other'

    @staticmethod
    def sanitize_query(value: Any, max_length: int = 240) -> str | None:
        if not isinstance(value, str) or not value.strip():
            return None
        if SENSITIVE_SQL.search(value):
            return '[conteúdo sensível ocultado]'
        safe = SQL_PRIVATE_TOKENS.sub(
            lambda match: '?' if match[0][0] in "'\"" else ' ', value
        )
        safe = NUMBER_LITERAL.sub('?', re.sub(r'\s+', ' ', safe).strip())
        return safe[:max_length]

    @classmethod
    def sanitize_digest_text(cls, value: Any, max_length: int = 500) -> str | None:
        return cls.sanitize_query(value, max_length)

    def collect_ranking(self) -> tuple[list[dict], bool] | None:
        table = 'performance_schema.events_statements_summary_by_digest'
        self.last_ranking_issue = None
        try:
            with self._connection() as connection, connection.cursor() as cursor:
                cursor.execute(f'SELECT * FROM {table} LIMIT 0')
                available = {str(column[0]).casefold() for column in cursor.description or ()}
                if not {'digest_text', 'count_star', 'sum_timer_wait'}.issubset(available):
                    self.last_ranking_issue = 'schema_unsupported'
                    self._diagnostics.failed('ranking_schema', RuntimeError('Required Performance Schema columns missing'))
                    return None
                columns = {
                    'schema': 'SCHEMA_NAME', 'digest': 'DIGEST', 'query_text': 'DIGEST_TEXT',
                    'executions': 'COUNT_STAR', 'total_timer_ps': 'SUM_TIMER_WAIT',
                    'average_timer_ps': 'AVG_TIMER_WAIT', 'max_timer_ps': 'MAX_TIMER_WAIT',
                    'rows_examined': 'SUM_ROWS_EXAMINED', 'rows_sent': 'SUM_ROWS_SENT',
                    'errors': 'SUM_ERRORS', 'warnings': 'SUM_WARNINGS',
                    'first_seen': 'FIRST_SEEN', 'last_seen': 'LAST_SEEN',
                }
                projections = [
                    f'{column} AS `{alias}`' if column.casefold() in available else f'NULL AS `{alias}`'
                    for alias, column in columns.items()
                ]
                selected: dict[tuple, dict] = {}
                limited = False
                for metric, column in RANKING_ORDER_COLUMNS.items():
                    order_column = (column if column.casefold() in available else
                                    'SUM_TIMER_WAIT / NULLIF(COUNT_STAR, 0)')
                    rows = self._fetch(
                        cursor,
                        f"SELECT {', '.join(projections)} FROM {table} "
                        'WHERE DIGEST_TEXT IS NOT NULL '
                        f'ORDER BY {order_column} DESC LIMIT %s',
                        (RANKING_LIMIT + 1,), f'ranking_{metric}',
                    )
                    if rows is None:
                        self.last_ranking_issue = 'query_failed'
                        return None
                    limited = limited or len(rows) > RANKING_LIMIT
                    for row in rows[:RANKING_LIMIT]:
                        key = (row.get('schema'), row.get('digest'), row.get('query_text'))
                        selected[key] = row
                return [self._normalize_digest(row) for row in selected.values()], limited
        except MysqlClientError:
            self.last_ranking_issue = 'connection_failed'
            return None
        except Exception as error:
            self.last_ranking_issue = 'normalization_failed'
            self._diagnostics.failed('ranking', error)
            return None

    def _normalize_digest(self, row: dict) -> dict:
        executions = optional_integer(row.get('executions')) or 0
        total = optional_integer(row.get('total_timer_ps'))
        average = optional_integer(row.get('average_timer_ps'))
        if average is None and total is not None and executions:
            average = total // executions
        query = self.sanitize_digest_text(row.get('query_text')) or '[query indisponível]'
        statement_type = self._statement_type(query)
        table_names = self._query_tables(query)
        transactional = statement_type in {'COMMIT', 'ROLLBACK', 'BEGIN', 'START', 'SAVEPOINT', 'SET'}
        internal_signature = bool(re.match(
            r'^(?:SHOW\s+GLOBAL\s+(?:STATUS|VARIABLES)|SHOW\s+FULL\s+PROCESSLIST|'
            r'SELECT\b.*\bFROM\s+`?performance_schema`?\.`?events_statements_summary_by_digest`?)',
            query, re.I | re.S,
        ))
        average_ms = round(average / 1_000_000_000, 3) if average is not None else None
        return {
            'schema': optional_text(row.get('schema')),
            'digest': optional_text(row.get('digest')),
            'query': query,
            'statement_type': statement_type,
            'tables': table_names,
            'transactional': transactional,
            'origin': 'sentinel' if internal_signature else 'unidentified',
            'source_application': None,
            'source_identification_method': 'query_signature' if internal_signature else 'not_identified',
            'source_confidence': 'low' if internal_signature else 'none',
            'endpoint': 'Não identificado',
            'high_cost': average_ms is not None and average_ms >= self._settings.mysql_cost_threshold_ms,
            'executions': executions,
            'timing': {
                'total_ms': round(total / 1_000_000_000, 3) if total is not None else None,
                'average_ms': average_ms,
                'max_ms': (
                    round(value / 1_000_000_000, 3)
                    if (value := optional_integer(row.get('max_timer_ps'))) is not None else None
                ),
            },
            'rows': {'examined': optional_integer(row.get('rows_examined')),
                     'sent': optional_integer(row.get('rows_sent'))},
            'errors': optional_integer(row.get('errors')),
            'warnings': optional_integer(row.get('warnings')),
            'first_seen': self._utc_timestamp(row.get('first_seen')),
            'last_seen': self._utc_timestamp(row.get('last_seen')),
            'last_execution_at': self._utc_timestamp(row.get('last_seen')),
        }

    @staticmethod
    def _statement_type(query: str) -> str:
        if query.startswith('['):
            return 'UNKNOWN'
        fallback = query.split(None, 1)[0].upper() if query else 'UNKNOWN'
        try:
            tree = sqlglot.parse_one(query, read='mysql')
        except Exception as error:
            MysqlClient._log_parser_issue(error)
            return fallback
        kind = getattr(tree, 'key', '').upper()
        return fallback if not kind or kind == 'COMMAND' else kind

    @staticmethod
    def _query_tables(query: str) -> list[str] | None:
        """Return table identifiers from the parsed SQL; None means unidentifiable."""
        if query.startswith('['):
            return None
        try:
            tree = sqlglot.parse_one(query, read='mysql')
        except Exception as error:
            MysqlClient._log_parser_issue(error)
            return None
        if tree is None:
            return None
        cte_names = {cte.alias_or_name.casefold() for cte in tree.find_all(exp.CTE)}
        names = list(dict.fromkeys(
            table.name for table in tree.find_all(exp.Table)
            if table.name and table.name.casefold() not in cte_names
        ))
        if names:
            return names
        if getattr(tree, 'key', '').casefold() == 'command':
            return None
        return []

    @staticmethod
    def _log_parser_issue(error: Exception) -> None:
        # Never include SQL text or parser messages, which can contain identifiers.
        issue = type(error).__name__
        if issue not in _SQL_PARSER_ISSUES:
            _SQL_PARSER_ISSUES.add(issue)
            logger.warning('MySQL operation=ranking_sql_parser failed: %s', issue)

    @staticmethod
    def _utc_timestamp(value: Any) -> Any:
        # Performance Schema TIMESTAMP values arrive without tzinfo in PyMySQL.
        # The connection session is UTC, so annotate those values before serialization.
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
