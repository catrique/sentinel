import re
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from app.core.config import Settings
from app.modules.database.entities.mysql_sample import MysqlRawSample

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
)
VARIABLE_NAMES = ('version', 'max_connections', 'innodb_page_size')
INTERNAL_SCHEMAS = ('information_schema', 'performance_schema', 'mysql', 'sys')
SENSITIVE_SQL = re.compile(
    r'\b(password|passwd|identified\s+by|token|secret|authorization|credential)\b',
    re.IGNORECASE,
)
STRING_LITERAL = re.compile(r"'(?:''|\\.|[^'])*'|\"(?:\"\"|\\.|[^\"])*\"")
NUMBER_LITERAL = re.compile(r'(?<![\w.])\d+(?:\.\d+)?(?![\w.])')
WHITESPACE = re.compile(r'\s+')
SQL_COMMENTS = re.compile(r'/\*.*?\*/|--[^\r\n]*|#[^\r\n]*', re.DOTALL)
HEX_LITERAL = re.compile(r'\b0x[0-9a-f]+\b', re.IGNORECASE)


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
        except pymysql.err.OperationalError as error:
            code = error.args[0] if error.args else None
            if code in {1044, 1045, 1698}:
                raise MysqlClientError(
                    'unavailable',
                    'Autenticação ou permissão do monitor MySQL recusada.',
                ) from None
            raise MysqlClientError(
                'offline', 'Não foi possível conectar ao servidor MySQL.'
            ) from None
        except (OSError, pymysql.MySQLError):
            raise MysqlClientError(
                'offline', 'Não foi possível conectar ao servidor MySQL.'
            ) from None

        try:
            with connection:
                with connection.cursor() as cursor:
                    status = self._name_value_rows(
                        cursor,
                        'SHOW GLOBAL STATUS WHERE Variable_name IN '
                        f"({','.join(['%s'] * len(STATUS_NAMES))})",
                        STATUS_NAMES,
                    )
                    variables = self._name_value_rows(
                        cursor,
                        'SHOW GLOBAL VARIABLES WHERE Variable_name IN '
                        f"({','.join(['%s'] * len(VARIABLE_NAMES))})",
                        VARIABLE_NAMES,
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
        except pymysql.MySQLError:
            raise MysqlClientError(
                'unavailable', 'Métricas básicas do MySQL não estão acessíveis.'
            ) from None

    @staticmethod
    def _name_value_rows(cursor, sql: str, names: tuple[str, ...]) -> dict[str, str]:
        cursor.execute(sql, names)
        return {
            str(row['Variable_name']): str(row['Value'])
            for row in cursor.fetchall()
        }

    def _schemas(self, cursor) -> tuple[dict, ...] | None:
        try:
            cursor.execute(
                """
                SELECT TABLE_SCHEMA AS `schema`,
                       COUNT(*) AS tables,
                       COALESCE(SUM(DATA_LENGTH + INDEX_LENGTH), 0) AS size_bytes
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA NOT IN (%s, %s, %s, %s)
                GROUP BY TABLE_SCHEMA
                ORDER BY size_bytes DESC
                """,
                INTERNAL_SCHEMAS,
            )
            return self.filter_internal_schemas(cursor.fetchall())
        except pymysql.MySQLError:
            return None

    def _tables(self, cursor) -> tuple[dict, ...] | None:
        try:
            cursor.execute(
                """
                SELECT TABLE_SCHEMA AS `schema`, TABLE_NAME AS `table`, ENGINE AS engine,
                       COALESCE(TABLE_ROWS, 0) AS rows_estimate,
                       COALESCE(DATA_LENGTH, 0) AS data_bytes,
                       COALESCE(INDEX_LENGTH, 0) AS index_bytes,
                       COALESCE(DATA_LENGTH + INDEX_LENGTH, 0) AS total_bytes
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA NOT IN (%s, %s, %s, %s)
                ORDER BY total_bytes DESC
                """,
                INTERNAL_SCHEMAS,
            )
            return tuple(self._normalize_table(row) for row in cursor.fetchall())
        except pymysql.MySQLError:
            return None

    def _processes(self, cursor) -> tuple[tuple[dict, ...] | None, str]:
        try:
            cursor.execute('SHOW FULL PROCESSLIST')
            items = []
            for row in cursor.fetchall():
                command = str(row.get('Command') or '')
                query = row.get('Info')
                if command.casefold() == 'sleep' or (
                    isinstance(query, str)
                    and query.strip().upper().startswith('SHOW FULL PROCESSLIST')
                ):
                    continue
                items.append(
                    {
                        'id': self._integer(row.get('Id')),
                        'user': str(row.get('User') or ''),
                        'database': self._optional_text(row.get('db')),
                        'command': command,
                        'running_seconds': self._integer(row.get('Time')),
                        'state': self._optional_text(row.get('State')),
                        'query_preview': self.sanitize_query(query),
                    }
                )
            return tuple(items), 'Queries em execução acessíveis.'
        except pymysql.MySQLError:
            return None, 'O usuário de monitoramento não pode consultar processos.'

    @staticmethod
    def sanitize_query(value: Any, max_length: int = 240) -> str | None:
        if not isinstance(value, str) or not value.strip():
            return None
        normalized = WHITESPACE.sub(' ', SQL_COMMENTS.sub(' ', value)).strip()
        if SENSITIVE_SQL.search(normalized):
            return '[conteúdo sensível ocultado]'
        normalized = STRING_LITERAL.sub('?', normalized)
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
            'size_bytes': MysqlClient._integer(row.get('size_bytes')),
        }

    @staticmethod
    def _normalize_table(row: dict) -> dict:
        return {
            'schema': str(row.get('schema') or ''),
            'table': str(row.get('table') or ''),
            'engine': MysqlClient._optional_text(row.get('engine')),
            'rows_estimate': MysqlClient._integer(row.get('rows_estimate')),
            'data_bytes': MysqlClient._integer(row.get('data_bytes')),
            'index_bytes': MysqlClient._integer(row.get('index_bytes')),
            'total_bytes': MysqlClient._integer(row.get('total_bytes')),
        }

    @staticmethod
    def _integer(value: Any) -> int:
        try:
            return max(0, int(value or 0))
        except (TypeError, ValueError, OverflowError):
            return 0

    @staticmethod
    def _optional_text(value: Any) -> str | None:
        return str(value) if value is not None else None
