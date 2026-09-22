import re
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from app.core.config import Settings
from app.modules.database.entities.mysql_sample import MysqlRawSample
from app.modules.database.services.mysql_diagnostics import MysqlDiagnostics
from app.modules.database.services.mysql_values import normalized_row, optional_integer, optional_text

STATUS_NAMES = (
    'Uptime',
    'Threads_connected',
    'Threads_running',
    'Aborted_connects',
    'Questions',
    'Queries',
    'Com_select',
    'Com_insert',
    'Com_update',
    'Com_delete',
    'Slow_queries',
    'Bytes_received',
    'Bytes_sent',
    'Innodb_buffer_pool_pages_total',
    'Innodb_buffer_pool_pages_data',
    'Innodb_buffer_pool_pages_dirty',
    'Innodb_buffer_pool_pages_free',
    'Innodb_page_size',
)
VARIABLE_NAMES = ('version', 'max_connections', 'innodb_page_size')
INTERNAL_SCHEMAS = ('information_schema', 'performance_schema', 'mysql', 'sys')
SENSITIVE_SQL = re.compile(
    r'\b(password|passwd|identified\s+by|token|secret|authorization|credential)\b',
    re.IGNORECASE,
)
NUMBER_LITERAL = re.compile(r'(?<![\w.])\d+(?:\.\d+)?(?:e[+-]?\d+)?(?![\w.])', re.IGNORECASE)
WHITESPACE = re.compile(r'\s+')
# Tokenize comments and quoted values together: a comment marker inside a
# literal must never leave part of that literal exposed. Hide unfinished tokens
# too, since the server may truncate the statement before returning it.
SQL_PRIVATE_TOKENS = re.compile(
    r"'(?:''|\\.|[^'\\])*(?:'|\Z)|\"(?:\"\"|\\.|[^\"\\])*(?:\"|\Z)"
    r'|`(?:``|[^`])*(?:`|\Z)|/\*.*?(?:\*/|\Z)|--[^\r\n]*|#[^\r\n]*',
    re.DOTALL,
)
HEX_LITERAL = re.compile(r'\b0x[0-9a-f]+\b', re.IGNORECASE)
CONNECTION_ERROR_CODES = {1040, 1927, 2002, 2003, 2006, 2013, 2055, 4031}


class MysqlClientError(Exception):
    def __init__(self, status: str, safe_message: str) -> None:
        super().__init__(safe_message)
        self.status = status
        self.safe_message = safe_message


class MysqlClient:
    def __init__(self, settings: Settings) -> None:
        self._host = settings.mysql_host
        self._port = settings.mysql_port
        self._user = settings.mysql_user
        self._password = settings.mysql_password.get_secret_value()
        self._connect_timeout = settings.mysql_connect_timeout
        self._diagnostics = MysqlDiagnostics()

    def collect(self, *, include_catalog: bool) -> MysqlRawSample:
        try:
            connection = pymysql.connect(
                host=self._host,
                port=self._port,
                user=self._user,
                password=self._password,
                connect_timeout=self._connect_timeout,
                read_timeout=self._connect_timeout,
                write_timeout=self._connect_timeout,
                autocommit=True,
                charset='utf8mb4',
                cursorclass=DictCursor,
            )
        except Exception as error:
            self._diagnostics.failed('connection', error)
            code = error.args[0] if error.args and type(error.args[0]) is int else None
            if code in {1044, 1045, 1698}:
                raise MysqlClientError(
                    'unavailable',
                    'Autenticação ou permissão do monitor MySQL recusada.',
                ) from None
            if isinstance(error, (OSError, pymysql.err.InterfaceError)) or code in CONNECTION_ERROR_CODES:
                raise MysqlClientError(
                    'offline', 'Não foi possível conectar ao servidor MySQL.'
                ) from None
            raise MysqlClientError('unavailable', 'Não foi possível coletar as métricas MySQL.') from None
        self._diagnostics.succeeded('connection')

        try:
            with connection:
                with connection.cursor() as cursor:
                    self._diagnostics.succeeded('cursor')
                    status = self._name_value_rows(
                        cursor,
                        'SHOW GLOBAL STATUS WHERE Variable_name IN '
                        f"({','.join(['%s'] * len(STATUS_NAMES))})",
                        STATUS_NAMES,
                        operation='global_status',
                    )
                    variables = self._name_value_rows(
                        cursor,
                        'SHOW GLOBAL VARIABLES WHERE Variable_name IN '
                        f"({','.join(['%s'] * len(VARIABLE_NAMES))})",
                        VARIABLE_NAMES,
                        operation='global_variables',
                    )
                    processes, processes_message = self._processes(cursor)
                    schemas = self._schemas(cursor) if include_catalog else None
                    tables = self._tables(cursor) if include_catalog else None
                    return MysqlRawSample(
                        status=status,
                        variables=variables,
                        schemas=schemas,
                        tables=tables,
                        processes=processes,
                        processes_message=processes_message,
                    )
        except MysqlClientError:
            raise
        except Exception as error:
            self._diagnostics.failed('cursor', error)
            self._raise_if_disconnected(error)
            raise MysqlClientError(
                'unavailable', 'Não foi possível iniciar a coleta MySQL.'
            ) from None

    def _name_value_rows(self, cursor, sql: str, names: tuple[str, ...], *, operation: str) -> dict[str, str | None]:
        rows = self._fetch_rows(cursor, sql, names, operation=operation)
        canonical = {name.casefold(): name for name in names}
        result = {}
        for row in rows or ():
            name = optional_text(row.get('variable_name'))
            if name is not None and name.casefold() in canonical:
                result[canonical[name.casefold()]] = optional_text(row.get('value'))
        if rows and not result:
            self._diagnostics.failed(operation + '.columns', KeyError('Variable_name'))
        elif result:
            self._diagnostics.succeeded(operation + '.columns')
        return result

    @staticmethod
    def _raise_if_disconnected(error: Exception) -> None:
        code = error.args[0] if error.args and type(error.args[0]) is int else None
        if isinstance(error, (OSError, pymysql.err.InterfaceError)) or code in CONNECTION_ERROR_CODES:
            raise MysqlClientError(
                'offline', 'A conexão com o servidor MySQL foi interrompida.'
            ) from None

    def _fetch_rows(self, cursor, sql: str, parameters: tuple = (), *, operation: str) -> tuple[dict, ...] | None:
        try:
            cursor.execute(sql, parameters)
            rows = []
            malformed = False
            for row in cursor.fetchall():
                try:
                    rows.append(normalized_row(row, cursor.description))
                except (TypeError, ValueError) as error:
                    malformed = True
                    self._diagnostics.failed(operation + '.rows', error)
            if not malformed:
                self._diagnostics.succeeded(operation + '.rows')
            self._diagnostics.succeeded(operation)
            return tuple(rows) if rows or not malformed else None
        except Exception as error:
            self._diagnostics.failed(operation, error)
            self._raise_if_disconnected(error)
            # Permission/unsupported-query errors affect only this section.
            # Never expose the driver's message, SQL, or connection credentials.
            return None

    def _schemas(self, cursor) -> tuple[dict, ...] | None:
        rows = self._fetch_rows(
            cursor,
            """
            SELECT TABLE_SCHEMA AS `schema`,
                   COUNT(*) AS tables,
                   CASE WHEN COUNT(DATA_LENGTH + INDEX_LENGTH) = COUNT(*)
                        THEN SUM(DATA_LENGTH + INDEX_LENGTH) END AS size_bytes
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA NOT IN (%s, %s, %s, %s)
            GROUP BY TABLE_SCHEMA
            ORDER BY size_bytes DESC
            """,
            INTERNAL_SCHEMAS,
            operation='catalog.schemas',
        )
        return self.filter_internal_schemas(rows) if rows is not None else None

    def _tables(self, cursor) -> tuple[dict, ...] | None:
        rows = self._fetch_rows(
            cursor,
            """
            SELECT TABLE_SCHEMA AS `schema`, TABLE_NAME AS `table`, ENGINE AS engine,
                   TABLE_ROWS AS rows_estimate,
                   DATA_LENGTH AS data_bytes,
                   INDEX_LENGTH AS index_bytes,
                   DATA_LENGTH + INDEX_LENGTH AS total_bytes
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA NOT IN (%s, %s, %s, %s)
            ORDER BY total_bytes DESC
            """,
            INTERNAL_SCHEMAS,
            operation='catalog.tables',
        )
        return tuple(self._normalize_table(row) for row in rows) if rows is not None else None

    def _processes(self, cursor) -> tuple[tuple[dict, ...] | None, str]:
        rows = self._fetch_rows(cursor, 'SHOW FULL PROCESSLIST', operation='processlist')
        if rows is None:
            return None, 'Processos indisponíveis por permissão ou suporte do servidor.'
        items = []
        for row in rows:
            command = optional_text(row.get('command')) or ''
            query = optional_text(row.get('info'))
            if command.casefold() == 'sleep' or (
                isinstance(query, str)
                and query.strip().upper().startswith('SHOW FULL PROCESSLIST')
            ):
                continue
            items.append(
                {
                    'id': self._integer(row.get('id')),
                    'user': optional_text(row.get('user')) or '',
                    'database': self._optional_text(row.get('db')),
                    'command': command,
                    'running_seconds': self._optional_integer(row.get('time')),
                    'state': self._optional_text(row.get('state')),
                    'query_preview': self.sanitize_query(query),
                }
            )
        return tuple(items), 'Queries em execução acessíveis.'

    @staticmethod
    def sanitize_query(value: Any, max_length: int = 240) -> str | None:
        if not isinstance(value, str) or not value.strip():
            return None
        # Backslash escapes depend on sql_mode; hide ambiguous statements.
        if '\\' in value or SENSITIVE_SQL.search(value):
            return '[conteúdo sensível ocultado]'
        normalized = SQL_PRIVATE_TOKENS.sub(
            lambda match: '?' if match[0][0] in "'\"`" else ' ', value
        )
        normalized = WHITESPACE.sub(' ', normalized).strip()
        normalized = HEX_LITERAL.sub('?', normalized)
        normalized = NUMBER_LITERAL.sub('?', normalized)
        return normalized[:max_length]

    @staticmethod
    def filter_internal_schemas(rows) -> tuple[dict, ...]:
        internal = {name.casefold() for name in INTERNAL_SCHEMAS}
        return tuple(
            MysqlClient._normalize_schema(row)
            for row in rows
            if str(row.get('schema') or '').casefold() not in internal
        )

    @staticmethod
    def _normalize_schema(row: dict) -> dict:
        return {
            'schema': str(row.get('schema') or ''),
            'tables': MysqlClient._integer(row.get('tables')),
            'size_bytes': MysqlClient._optional_integer(row.get('size_bytes')),
        }

    @staticmethod
    def _normalize_table(row: dict) -> dict:
        return {
            'schema': str(row.get('schema') or ''),
            'table': str(row.get('table') or ''),
            'engine': MysqlClient._optional_text(row.get('engine')),
            'rows_estimate': MysqlClient._optional_integer(row.get('rows_estimate')),
            'data_bytes': MysqlClient._optional_integer(row.get('data_bytes')),
            'index_bytes': MysqlClient._optional_integer(row.get('index_bytes')),
            'total_bytes': MysqlClient._optional_integer(row.get('total_bytes')),
        }

    @staticmethod
    def _integer(value: Any) -> int:
        return MysqlClient._optional_integer(value) or 0

    @staticmethod
    def _optional_integer(value: Any) -> int | None:
        return optional_integer(value)

    @staticmethod
    def _optional_text(value: Any) -> str | None:
        return optional_text(value)
