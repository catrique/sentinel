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
DIGEST_PRIVATE_TOKENS = re.compile(
    r"'(?:''|\\.|[^'\\])*(?:'|\Z)|\"(?:\"\"|\\.|[^\"\\])*(?:\"|\Z)"
    r'|/\*.*?(?:\*/|\Z)|--[^\r\n]*|#[^\r\n]*',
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
        self._metadata_view = settings.mysql_metadata_view
        self._column_metadata_view = settings.mysql_column_metadata_view
        self._index_metadata_view = settings.mysql_index_metadata_view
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
                    columns = self._columns(cursor) if include_catalog else None
                    indexes = self._indexes(cursor) if include_catalog else None
                    return MysqlRawSample(
                        status=status,
                        variables=variables,
                        schemas=schemas,
                        tables=tables,
                        columns=columns,
                        indexes=indexes,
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
        source, columns = self._catalog_source()
        rows = self._fetch_rows(
            cursor,
            f"""
            SELECT {columns['schema']} AS `schema`,
                   COUNT(*) AS tables,
                   SUM({columns['data']}) AS data_bytes,
                   SUM({columns['index']}) AS index_bytes,
                   SUM({columns['data']} + {columns['index']}) AS total_bytes,
                   SUM({columns['free']}) AS data_free_bytes,
                   MAX({columns['update_time']}) AS last_updated_at
            FROM {source}
            WHERE {columns['schema']} NOT IN (%s, %s, %s, %s)
            GROUP BY {columns['schema']}
            ORDER BY total_bytes DESC
            """,
            INTERNAL_SCHEMAS,
            operation='catalog.schemas',
        )
        return self.filter_internal_schemas(rows) if rows is not None else None

    def _tables(self, cursor) -> tuple[dict, ...] | None:
        source, columns = self._catalog_source()
        rows = self._fetch_rows(
            cursor,
            f"""
            SELECT {columns['schema']} AS `schema`, {columns['table']} AS `table`,
                   {columns['engine']} AS engine, {columns['rows']} AS rows_estimate,
                   {columns['data']} AS data_bytes, {columns['index']} AS index_bytes,
                   {columns['data']} + {columns['index']} AS total_bytes,
                   {columns['free']} AS data_free_bytes,
                   {columns['auto_increment']} AS auto_increment,
                   {columns['create_time']} AS create_time,
                   {columns['update_time']} AS update_time
            FROM {source}
            WHERE {columns['schema']} NOT IN (%s, %s, %s, %s)
            ORDER BY total_bytes DESC
            """,
            INTERNAL_SCHEMAS,
            operation='catalog.tables',
        )
        return tuple(self._normalize_table(row) for row in rows) if rows is not None else None

    def _catalog_source(self) -> tuple[str, dict[str, str]]:
        if self._metadata_view:
            schema_name, view_name = self._metadata_view.split('.', 1)
            return (
                f'`{schema_name}`.`{view_name}`',
                {
                    'schema': '`schema_name`', 'table': '`table_name`',
                    'engine': '`engine`', 'rows': '`rows_estimate`',
                    'data': '`data_bytes`', 'index': '`index_bytes`',
                    'free': '`data_free_bytes`', 'auto_increment': 'NULL',
                    'create_time': 'NULL', 'update_time': 'NULL',
                },
            )
        return (
            'information_schema.TABLES',
            {
                'schema': 'TABLE_SCHEMA', 'table': 'TABLE_NAME', 'engine': 'ENGINE',
                'rows': 'TABLE_ROWS', 'data': 'DATA_LENGTH', 'index': 'INDEX_LENGTH',
                'free': 'DATA_FREE', 'auto_increment': 'AUTO_INCREMENT',
                'create_time': 'CREATE_TIME', 'update_time': 'UPDATE_TIME',
            },
        )

    def _columns(self, cursor) -> tuple[dict, ...] | None:
        if self._column_metadata_view:
            schema_name, view_name = self._column_metadata_view.split('.', 1)
            source = f'`{schema_name}`.`{view_name}`'
            columns = {
                'schema': 'table_schema', 'table': 'table_name',
                'name': 'column_name', 'position': 'ordinal_position',
                'data_type': 'data_type', 'column_type': 'column_type',
                'nullable': 'is_nullable', 'key': 'column_key', 'extra': 'extra',
            }
        else:
            source = 'information_schema.COLUMNS'
            columns = {
                'schema': 'TABLE_SCHEMA', 'table': 'TABLE_NAME',
                'name': 'COLUMN_NAME', 'position': 'ORDINAL_POSITION',
                'data_type': 'DATA_TYPE', 'column_type': 'COLUMN_TYPE',
                'nullable': 'IS_NULLABLE', 'key': 'COLUMN_KEY', 'extra': 'EXTRA',
            }
        rows = self._fetch_rows(
            cursor,
            f"""
            SELECT {columns['schema']} AS `schema`, {columns['table']} AS `table`,
                   {columns['name']} AS `name`, {columns['position']} AS ordinal_position,
                   {columns['data_type']} AS data_type,
                   {columns['column_type']} AS column_type,
                   {columns['nullable']} AS is_nullable,
                   {columns['key']} AS column_key, {columns['extra']} AS extra
            FROM {source}
            WHERE {columns['schema']} NOT IN (%s, %s, %s, %s)
            ORDER BY {columns['schema']}, {columns['table']}, {columns['position']}
            """,
            INTERNAL_SCHEMAS,
            operation='catalog.columns',
        )
        return tuple(self._normalize_column(row) for row in rows) if rows is not None else None

    def _indexes(self, cursor) -> tuple[dict, ...] | None:
        if self._index_metadata_view:
            schema_name, view_name = self._index_metadata_view.split('.', 1)
            source = f'`{schema_name}`.`{view_name}`'
            columns = {
                'schema': 'table_schema', 'table': 'table_name',
                'name': 'index_name', 'non_unique': 'non_unique',
                'position': 'seq_in_index', 'column': 'column_name',
                'type': 'index_type',
            }
        else:
            source = 'information_schema.STATISTICS'
            columns = {
                'schema': 'TABLE_SCHEMA', 'table': 'TABLE_NAME',
                'name': 'INDEX_NAME', 'non_unique': 'NON_UNIQUE',
                'position': 'SEQ_IN_INDEX', 'column': 'COLUMN_NAME',
                'type': 'INDEX_TYPE',
            }
        rows = self._fetch_rows(
            cursor,
            f"""
            SELECT {columns['schema']} AS `schema`, {columns['table']} AS `table`,
                   {columns['name']} AS index_name,
                   {columns['non_unique']} AS non_unique,
                   {columns['position']} AS seq_in_index,
                   {columns['column']} AS column_name,
                   {columns['type']} AS index_type
            FROM {source}
            WHERE {columns['schema']} NOT IN (%s, %s, %s, %s)
            ORDER BY {columns['schema']}, {columns['table']},
                     {columns['name']}, {columns['position']}
            """,
            INTERNAL_SCHEMAS,
            operation='catalog.indexes',
        )
        return tuple(
            item for row in (rows or ())
            if (item := self._normalize_index_row(row)) is not None
        ) if rows is not None else None

    def _processes(self, cursor) -> tuple[tuple[dict, ...] | None, str]:
        rows = self._fetch_rows(cursor, 'SHOW FULL PROCESSLIST', operation='processlist')
        if rows is None:
            return None, 'Processos indisponíveis por permissão ou suporte do servidor.'
        items = []
        for row in rows:
            command = optional_text(row.get('command')) or ''
            query = optional_text(row.get('info'))
            if isinstance(query, str) and query.strip().upper().startswith('SHOW FULL PROCESSLIST'):
                continue
            category = self.classify_process(command, query)
            items.append(
                {
                    'id': self._integer(row.get('id')),
                    'user': optional_text(row.get('user')) or '',
                    'host': optional_text(row.get('host')) or '',
                    'database': self._optional_text(row.get('db')),
                    'command': command,
                    'running_seconds': self._optional_integer(row.get('time')),
                    'state': self._optional_text(row.get('state')),
                    'query_preview': self.sanitize_query(query),
                    'category': category,
                }
            )
        return tuple(items), 'Conexões abertas acessíveis ao usuário de monitoramento.'

    @staticmethod
    def classify_process(command: str, query: Any) -> str:
        normalized = command.casefold().strip()
        if normalized == 'sleep':
            return 'sleep'
        if normalized == 'daemon':
            return 'daemon'
        if normalized in {'query', 'execute'} or (
            isinstance(query, str) and bool(query.strip())
        ):
            return 'executing'
        return 'other'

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
    def sanitize_digest_text(value: Any, max_length: int = 500) -> str | None:
        if not isinstance(value, str) or not value.strip():
            return None
        if '\\' in value or SENSITIVE_SQL.search(value):
            return '[conteúdo sensível ocultado]'
        normalized = DIGEST_PRIVATE_TOKENS.sub(
            lambda match: '?' if match[0][0] in "'\"" else ' ', value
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
        total_bytes = MysqlClient._optional_integer(
            row.get('total_bytes', row.get('size_bytes'))
        )
        return {
            'schema': str(row.get('schema') or ''),
            'tables': MysqlClient._integer(row.get('tables')),
            'data_bytes': MysqlClient._optional_integer(row.get('data_bytes')),
            'index_bytes': MysqlClient._optional_integer(row.get('index_bytes')),
            'total_bytes': total_bytes,
            'size_bytes': total_bytes,
            'data_free_bytes': MysqlClient._optional_integer(row.get('data_free_bytes')),
            'predominant_engine': MysqlClient._optional_text(row.get('predominant_engine')),
            'last_updated_at': row.get('last_updated_at'),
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
            'data_free_bytes': MysqlClient._optional_integer(row.get('data_free_bytes')),
            'auto_increment': MysqlClient._optional_integer(row.get('auto_increment')),
            'create_time': row.get('create_time'),
            'update_time': row.get('update_time'),
        }

    @staticmethod
    def _normalize_column(row: dict) -> dict:
        extra = optional_text(row.get('extra')) or ''
        return {
            'schema': str(row.get('schema') or ''),
            'table': str(row.get('table') or ''),
            'name': str(row.get('name') or ''),
            'ordinal_position': MysqlClient._integer(row.get('ordinal_position')),
            'data_type': optional_text(row.get('data_type')) or '',
            'column_type': optional_text(row.get('column_type')) or '',
            'nullable': (optional_text(row.get('is_nullable')) or '').casefold() == 'yes',
            # COLUMN_DEFAULT is deliberately never queried.
            'default': None,
            'primary_key': (optional_text(row.get('column_key')) or '').casefold() == 'pri',
            'auto_increment': 'auto_increment' in extra.casefold(),
        }

    @staticmethod
    def _normalize_index_row(row: dict) -> dict | None:
        column = optional_text(row.get('column_name'))
        if not column:
            return None
        return {
            'schema': str(row.get('schema') or ''),
            'table': str(row.get('table') or ''),
            'index_name': optional_text(row.get('index_name')) or '',
            'unique': MysqlClient._optional_integer(row.get('non_unique')) == 0,
            'position': MysqlClient._integer(row.get('seq_in_index')),
            'column': column,
            'index_type': optional_text(row.get('index_type')),
        }

    def collect_query_digests(
        self,
        *,
        search: str | None,
        schema: str | None,
        sort: str,
        direction: str,
        page: int,
        page_size: int,
        errors_only: bool,
        digest: str | None = None,
    ) -> tuple[tuple[dict, ...], int] | None:
        table = 'performance_schema.events_statements_summary_by_digest'
        connection = self._insights_connection()
        try:
            with connection:
                with connection.cursor() as cursor:
                    columns = self._available_columns(cursor, table, 'digests.capability')
                    if not {'digest_text', 'count_star'}.issubset(columns):
                        return None
                    clauses = ['DIGEST_TEXT IS NOT NULL']
                    parameters: list[Any] = []
                    if 'schema_name' in columns:
                        clauses.append('SCHEMA_NAME NOT IN (%s, %s, %s, %s)')
                        parameters.extend(INTERNAL_SCHEMAS)
                        if schema:
                            clauses.append('SCHEMA_NAME = %s')
                            parameters.append(schema)
                    if search:
                        clauses.append('DIGEST_TEXT LIKE %s')
                        parameters.append(f'%{search}%')
                    if digest:
                        if 'digest' not in columns:
                            return None
                        clauses.append('DIGEST = %s')
                        parameters.append(digest)
                    if errors_only:
                        if 'sum_errors' not in columns:
                            return ((), 0)
                        clauses.append('SUM_ERRORS > 0')
                    where = ' AND '.join(clauses)
                    count_rows = self._fetch_rows(
                        cursor,
                        f'SELECT COUNT(*) AS total FROM {table} WHERE {where}',
                        tuple(parameters),
                        operation='digests.count',
                    )
                    if count_rows is None:
                        return None
                    total = self._integer(count_rows[0].get('total')) if count_rows else 0
                    selected = {
                        'schema': 'SCHEMA_NAME', 'digest': 'DIGEST',
                        'query_text': 'DIGEST_TEXT', 'executions': 'COUNT_STAR',
                        'total_timer_ps': 'SUM_TIMER_WAIT',
                        'average_timer_ps': 'AVG_TIMER_WAIT',
                        'max_timer_ps': 'MAX_TIMER_WAIT',
                        'rows_examined': 'SUM_ROWS_EXAMINED',
                        'rows_sent': 'SUM_ROWS_SENT', 'errors': 'SUM_ERRORS',
                        'warnings': 'SUM_WARNINGS', 'first_seen': 'FIRST_SEEN',
                        'last_seen': 'LAST_SEEN',
                    }
                    projections = [
                        f'{column} AS `{alias}`'
                        if column.casefold() in columns else f'NULL AS `{alias}`'
                        for alias, column in selected.items()
                    ]
                    sort_columns = {
                        'executions': 'COUNT_STAR', 'total_ms': 'SUM_TIMER_WAIT',
                        'average_ms': 'AVG_TIMER_WAIT', 'max_ms': 'MAX_TIMER_WAIT',
                        'rows_examined': 'SUM_ROWS_EXAMINED',
                        'rows_sent': 'SUM_ROWS_SENT', 'errors': 'SUM_ERRORS',
                        'last_seen': 'LAST_SEEN',
                    }
                    order_column = sort_columns.get(sort, 'SUM_TIMER_WAIT')
                    if (
                        sort == 'average_ms'
                        and 'avg_timer_wait' not in columns
                        and {'sum_timer_wait', 'count_star'}.issubset(columns)
                    ):
                        order_column = 'SUM_TIMER_WAIT / NULLIF(COUNT_STAR, 0)'
                    elif order_column.casefold() not in columns:
                        order_column = 'COUNT_STAR'
                    order = 'ASC' if direction == 'asc' else 'DESC'
                    data_parameters = (*parameters, page_size, (page - 1) * page_size)
                    rows = self._fetch_rows(
                        cursor,
                        f"SELECT {', '.join(projections)} FROM {table} "
                        f'WHERE {where} ORDER BY {order_column} {order} LIMIT %s OFFSET %s',
                        data_parameters,
                        operation='digests.rows',
                    )
                    if rows is None:
                        return None
                    return tuple(self._normalize_digest(row) for row in rows), total
        except MysqlClientError:
            return None
        except Exception as error:
            self._diagnostics.failed('digests', error)
            self._raise_if_disconnected(error)
            return None

    def collect_table_activity(
        self,
        *,
        search: str | None,
        schema: str | None,
        sort: str,
        direction: str,
        page: int,
        page_size: int,
    ) -> tuple[tuple[dict, ...], int] | None:
        table = 'performance_schema.table_io_waits_summary_by_table'
        connection = self._insights_connection()
        try:
            with connection:
                with connection.cursor() as cursor:
                    columns = self._available_columns(cursor, table, 'table_io.capability')
                    if not {'object_schema', 'object_name'}.issubset(columns):
                        return None
                    clauses = ['OBJECT_SCHEMA NOT IN (%s, %s, %s, %s)']
                    parameters: list[Any] = list(INTERNAL_SCHEMAS)
                    if schema:
                        clauses.append('OBJECT_SCHEMA = %s')
                        parameters.append(schema)
                    if search:
                        clauses.append('OBJECT_NAME LIKE %s')
                        parameters.append(f'%{search}%')
                    where = ' AND '.join(clauses)
                    count_rows = self._fetch_rows(
                        cursor,
                        f'SELECT COUNT(*) AS total FROM {table} WHERE {where}',
                        tuple(parameters),
                        operation='table_io.count',
                    )
                    if count_rows is None:
                        return None
                    total = self._integer(count_rows[0].get('total')) if count_rows else 0
                    selected = {
                        'schema': 'OBJECT_SCHEMA', 'table': 'OBJECT_NAME',
                        'operations': 'COUNT_STAR', 'total_timer_ps': 'SUM_TIMER_WAIT',
                        'reads': 'COUNT_READ', 'writes': 'COUNT_WRITE',
                        'fetches': 'COUNT_FETCH', 'inserts': 'COUNT_INSERT',
                        'updates': 'COUNT_UPDATE', 'deletes': 'COUNT_DELETE',
                    }
                    projections = [
                        f'{column} AS `{alias}`'
                        if column.casefold() in columns else f'NULL AS `{alias}`'
                        for alias, column in selected.items()
                    ]
                    sort_columns = {
                        'schema': 'OBJECT_SCHEMA', 'table': 'OBJECT_NAME',
                        'operations': 'COUNT_STAR', 'reads': 'COUNT_READ',
                        'writes': 'COUNT_WRITE', 'inserts': 'COUNT_INSERT',
                        'updates': 'COUNT_UPDATE', 'deletes': 'COUNT_DELETE',
                        'total_wait_ms': 'SUM_TIMER_WAIT',
                    }
                    order_column = sort_columns.get(sort, 'COUNT_STAR')
                    if sort == 'reads' and 'count_read' not in columns and 'count_fetch' in columns:
                        order_column = 'COUNT_FETCH'
                    elif (
                        sort == 'writes'
                        and 'count_write' not in columns
                        and {'count_insert', 'count_update', 'count_delete'}.issubset(columns)
                    ):
                        order_column = 'COUNT_INSERT + COUNT_UPDATE + COUNT_DELETE'
                    elif order_column.casefold() not in columns:
                        order_column = 'OBJECT_SCHEMA'
                    order = 'ASC' if direction == 'asc' else 'DESC'
                    rows = self._fetch_rows(
                        cursor,
                        f"SELECT {', '.join(projections)} FROM {table} "
                        f'WHERE {where} ORDER BY {order_column} {order} LIMIT %s OFFSET %s',
                        (*parameters, page_size, (page - 1) * page_size),
                        operation='table_io.rows',
                    )
                    if rows is None:
                        return None
                    return tuple(self._normalize_table_activity(row) for row in rows), total
        except MysqlClientError:
            return None
        except Exception as error:
            self._diagnostics.failed('table_io', error)
            self._raise_if_disconnected(error)
            return None

    def _insights_connection(self):
        try:
            return pymysql.connect(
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
            self._diagnostics.failed('insights.connection', error)
            return None

    def _available_columns(self, cursor, table: str, operation: str) -> set[str]:
        try:
            cursor.execute(f'SELECT * FROM {table} LIMIT 0', ())
            columns = {
                str(column[0]).casefold()
                for column in (cursor.description or ())
                if column and column[0]
            }
            self._diagnostics.succeeded(operation)
            return columns
        except Exception as error:
            self._diagnostics.failed(operation, error)
            self._raise_if_disconnected(error)
            return set()

    @staticmethod
    def performance_schema_timer_to_ms(value: Any) -> float | None:
        timer = optional_integer(value)
        if timer is None:
            return None
        return round(timer / 1_000_000_000, 3)

    @classmethod
    def _normalize_digest(cls, row: dict) -> dict:
        executions = cls._integer(row.get('executions'))
        total_ps = cls._optional_integer(row.get('total_timer_ps'))
        average_ps = cls._optional_integer(row.get('average_timer_ps'))
        if average_ps is None and total_ps is not None and executions:
            average_ps = total_ps // executions
        return {
            'schema': cls._optional_text(row.get('schema')),
            'digest': cls._optional_text(row.get('digest')),
            'query': cls.sanitize_digest_text(row.get('query_text'), max_length=500)
            or '[query normalizada indisponível]',
            'executions': executions,
            'timing': {
                'total_ms': cls.performance_schema_timer_to_ms(total_ps),
                'average_ms': cls.performance_schema_timer_to_ms(average_ps),
                'max_ms': cls.performance_schema_timer_to_ms(row.get('max_timer_ps')),
            },
            'rows': {
                'examined': cls._optional_integer(row.get('rows_examined')),
                'sent': cls._optional_integer(row.get('rows_sent')),
            },
            'errors': cls._optional_integer(row.get('errors')),
            'warnings': cls._optional_integer(row.get('warnings')),
            'first_seen': row.get('first_seen'),
            'last_seen': row.get('last_seen'),
        }

    @classmethod
    def _normalize_table_activity(cls, row: dict) -> dict:
        inserts = cls._optional_integer(row.get('inserts'))
        updates = cls._optional_integer(row.get('updates'))
        deletes = cls._optional_integer(row.get('deletes'))
        writes = cls._optional_integer(row.get('writes'))
        if writes is None and None not in (inserts, updates, deletes):
            writes = (inserts or 0) + (updates or 0) + (deletes or 0)
        reads = cls._optional_integer(row.get('reads'))
        fetches = cls._optional_integer(row.get('fetches'))
        if reads is None:
            reads = fetches
        return {
            'schema': str(row.get('schema') or ''),
            'table': str(row.get('table') or ''),
            'operations': cls._optional_integer(row.get('operations')),
            'reads': reads,
            'writes': writes,
            'fetches': fetches,
            'inserts': inserts,
            'updates': updates,
            'deletes': deletes,
            'total_wait_ms': cls.performance_schema_timer_to_ms(row.get('total_timer_ps')),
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
