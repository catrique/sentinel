import copy
import hashlib
import threading
from collections import OrderedDict
from typing import Iterable

from sqlglot import exp, parse_one
from sqlglot.errors import SqlglotError

from app.modules.database.queries.database_schema import (
    DatabaseIndexMetadata,
    DatabaseQueryAlias,
    DatabaseQueryColumnReference,
    DatabaseQueryCondition,
    DatabaseQueryJoin,
    DatabaseQueryStructure,
    DatabaseQueryTableReference,
    DatabaseRelatedIndex,
)

PARSE_CACHE_SIZE = 512
MAX_EXPRESSION_LENGTH = 500
NON_STRUCTURAL_STATEMENTS = {'COMMIT', 'ROLLBACK', 'TRANSACTION', 'SET', 'USE'}


class MysqlQueryAnalyzer:
    """Static SQLGlot analysis. This service never receives a database connection."""

    def __init__(self, cache_size: int = PARSE_CACHE_SIZE) -> None:
        self._cache_size = cache_size
        self._cache: OrderedDict[str, DatabaseQueryStructure] = OrderedDict()
        self._lock = threading.Lock()
        self._parse_count = 0

    @property
    def parse_count(self) -> int:
        return self._parse_count

    def analyze(self, query: str, digest: str | None = None) -> DatabaseQueryStructure:
        key = digest or hashlib.sha256(query.encode('utf-8')).hexdigest()
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                return cached.model_copy(deep=True)

        structure = self._parse(query)
        with self._lock:
            self._cache[key] = structure.model_copy(deep=True)
            self._cache.move_to_end(key)
            while len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return structure

    def _parse(self, query: str) -> DatabaseQueryStructure:
        self._parse_count += 1
        try:
            root = parse_one(query, dialect='mysql')
        # Performance Schema can truncate DIGEST_TEXT in the middle of a quoted
        # identifier. SQLGlot reports that as TokenError (a SqlglotError), not
        # ParseError. One incomplete digest must not make the whole endpoint fail.
        except (SqlglotError, ValueError, TypeError, RecursionError):
            return DatabaseQueryStructure(
                status='unavailable',
                message='Análise estrutural indisponível para este comando.',
            )

        statement_type = self._statement_type(root, query)
        cte_names = {
            cte.alias_or_name.casefold()
            for cte in root.find_all(exp.CTE)
            if cte.alias_or_name
        }
        table_nodes = [
            table for table in root.find_all(exp.Table)
            if table.name and (table.db or table.name.casefold() not in cte_names)
        ]
        tables = [self._table_reference(table) for table in table_nodes]
        aliases = [
            DatabaseQueryAlias(
                alias=table.alias_or_name,
                schema=table.db or None,
                table=table.name,
            )
            for table in table_nodes
            if table.alias and table.alias_or_name.casefold() != table.name.casefold()
        ]
        alias_candidates: dict[str, set[str]] = {}
        for table in table_nodes:
            qualified = self._qualified_table(table)
            alias_candidates.setdefault(table.alias_or_name.casefold(), set()).add(
                qualified
            )
            alias_candidates.setdefault(table.name.casefold(), set()).add(qualified)
        alias_map = {
            name: next(iter(candidates))
            for name, candidates in alias_candidates.items()
            if len(candidates) == 1
        }

        if not tables and statement_type in NON_STRUCTURAL_STATEMENTS:
            return DatabaseQueryStructure(
                status='not_applicable',
                message='Este comando não possui estrutura de tabelas/colunas.',
                statement_type=statement_type,
            )

        selected_columns: list[DatabaseQueryColumnReference] = []
        for select in root.find_all(exp.Select):
            for projection in select.expressions:
                if isinstance(projection, exp.Star):
                    selected_columns.append(self._star_reference(None))
                    continue
                if isinstance(projection, exp.Column) and projection.is_star:
                    selected_columns.append(self._star_reference(projection.table or None))
                    continue
                selected_columns.extend(self._column_references(projection, alias_map))

        where_conditions = [
            self._condition(condition, alias_map)
            for where in root.find_all(exp.Where)
            for condition in self._split_and(where.this)
        ]
        joins = []
        for join in root.find_all(exp.Join):
            joined = join.this if isinstance(join.this, exp.Table) else None
            side = str(join.args.get('side') or '').upper()
            kind = str(join.args.get('kind') or '').upper()
            join_type = ' '.join(part for part in (side, kind, 'JOIN') if part)
            on = join.args.get('on')
            joins.append(
                DatabaseQueryJoin(
                    join_type=join_type,
                    table=self._table_reference(joined) if joined is not None else None,
                    condition=self._condition(on, alias_map) if on is not None else None,
                )
            )

        group_by = [
            self._resolved_sql(item, alias_map)
            for group in root.find_all(exp.Group)
            for item in group.expressions
        ]
        order_by = [
            self._resolved_sql(item, alias_map)
            for order in root.find_all(exp.Order)
            for item in order.expressions
        ]
        limit = root.args.get('limit')
        limit_expression = (
            self._safe_sql(limit.expression) if isinstance(limit, exp.Limit) else None
        )
        schemas = sorted({table.schema_name for table in tables if table.schema_name})
        return DatabaseQueryStructure(
            status='available',
            message='Estrutura extraída estaticamente do SQL normalizado.',
            statement_type=statement_type,
            schemas=schemas,
            tables=self._deduplicate_models(tables),
            aliases=aliases,
            selected_columns=self._deduplicate_models(selected_columns),
            where_conditions=where_conditions,
            joins=joins,
            group_by=group_by,
            order_by=order_by,
            limit=limit_expression,
            has_subqueries=any(True for _ in root.find_all(exp.Subquery)),
            ctes=sorted(cte_names),
        )

    @staticmethod
    def _statement_type(root: exp.Expression, query: str) -> str:
        if isinstance(root, exp.Transaction) and query.lstrip().upper().startswith('BEGIN'):
            return 'BEGIN'
        return root.key.upper()

    @staticmethod
    def _table_reference(table: exp.Table) -> DatabaseQueryTableReference:
        return DatabaseQueryTableReference(
            schema=table.db or None,
            table=table.name,
            alias=(
                table.alias_or_name
                if table.alias and table.alias_or_name.casefold() != table.name.casefold()
                else None
            ),
        )

    @staticmethod
    def _qualified_table(table: exp.Table) -> str:
        return f'{table.db}.{table.name}' if table.db else table.name

    def _column_references(
        self, expression: exp.Expression, alias_map: dict[str, str]
    ) -> list[DatabaseQueryColumnReference]:
        references = []
        for column in expression.find_all(exp.Column):
            qualifier = column.table or None
            references.append(
                DatabaseQueryColumnReference(
                    name=column.name,
                    qualifier=qualifier,
                    resolved_table=(
                        alias_map.get(qualifier.casefold()) if qualifier else None
                    ),
                    expression=self._safe_sql(column),
                )
            )
        return references

    @staticmethod
    def _star_reference(qualifier: str | None) -> DatabaseQueryColumnReference:
        return DatabaseQueryColumnReference(
            name='*', qualifier=qualifier, resolved_table=None,
            expression=f'{qualifier}.*' if qualifier else '*',
        )

    def _condition(
        self, expression: exp.Expression, alias_map: dict[str, str]
    ) -> DatabaseQueryCondition:
        return DatabaseQueryCondition(
            expression=self._safe_sql(expression),
            resolved_expression=self._resolved_sql(expression, alias_map),
            columns=self._column_references(expression, alias_map),
        )

    @classmethod
    def _split_and(cls, expression: exp.Expression) -> Iterable[exp.Expression]:
        if isinstance(expression, exp.And):
            yield from cls._split_and(expression.left)
            yield from cls._split_and(expression.right)
        else:
            yield expression

    def _resolved_sql(
        self, expression: exp.Expression, alias_map: dict[str, str]
    ) -> str:
        resolved = copy.deepcopy(expression)
        for column in resolved.find_all(exp.Column):
            qualifier = column.table
            target = alias_map.get(qualifier.casefold()) if qualifier else None
            if target:
                schema, separator, table = target.partition('.')
                column.set('table', exp.to_identifier(table if separator else schema))
                column.set('db', exp.to_identifier(schema) if separator else None)
        return self._safe_sql(resolved)

    @staticmethod
    def _safe_sql(expression: exp.Expression) -> str:
        safe = copy.deepcopy(expression)
        for literal in list(safe.find_all(exp.Literal)):
            literal.replace(exp.Placeholder())
        return safe.sql(dialect='mysql')[:MAX_EXPRESSION_LENGTH]

    @staticmethod
    def _deduplicate_models(items: list):
        seen = set()
        result = []
        for item in items:
            key = item.model_dump_json(by_alias=True)
            if key not in seen:
                seen.add(key)
                result.append(item)
        return result

    @staticmethod
    def correlate_indexes(
        structure: DatabaseQueryStructure,
        indexes_by_table: dict[tuple[str, str], list[DatabaseIndexMetadata]],
        default_schema: str | None,
    ) -> list[DatabaseRelatedIndex]:
        condition_columns = [
            column
            for condition in structure.where_conditions
            for column in condition.columns
        ] + [
            column
            for join in structure.joins if join.condition
            for column in join.condition.columns
        ]
        related: list[DatabaseRelatedIndex] = []
        seen: set[tuple[str, str, str]] = set()
        for column in condition_columns:
            resolved = column.resolved_table
            if not resolved:
                continue
            schema, separator, table = resolved.partition('.')
            if not separator:
                table, schema = schema, default_schema or ''
            for index in indexes_by_table.get((schema.casefold(), table.casefold()), []):
                names = [item.name for item in index.columns]
                if column.name.casefold() not in {name.casefold() for name in names}:
                    continue
                key = (resolved.casefold(), column.name.casefold(), index.name.casefold())
                if key in seen:
                    continue
                seen.add(key)
                related.append(
                    DatabaseRelatedIndex(
                        column=column.name,
                        resolved_table=resolved,
                        index_name=index.name,
                        index_columns=names,
                    )
                )
        return related
