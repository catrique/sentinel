import unittest

from app.modules.database.queries.database_schema import (
    DatabaseIndexColumn,
    DatabaseIndexMetadata,
)
from app.modules.database.services.mysql_query_analyzer import MysqlQueryAnalyzer


QUERY = """
SELECT p.id, p.status, pe.nome
FROM processos p
LEFT JOIN pericias pe ON pe.processo_id = p.id
WHERE p.status = ? AND p.created_at >= ?
ORDER BY p.created_at DESC
LIMIT ?
"""


class MysqlQueryAnalyzerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = MysqlQueryAnalyzer()

    def test_extracts_tables(self) -> None:
        structure = self.analyzer.analyze(QUERY)
        self.assertEqual([item.table for item in structure.tables], ['processos', 'pericias'])

    def test_extracts_selected_columns(self) -> None:
        structure = self.analyzer.analyze(QUERY)
        self.assertEqual(
            [item.expression for item in structure.selected_columns],
            ['p.id', 'p.status', 'pe.nome'],
        )

    def test_extracts_where_with_placeholder(self) -> None:
        structure = self.analyzer.analyze(QUERY)
        self.assertEqual(
            [item.resolved_expression for item in structure.where_conditions],
            ['processos.status = ?', 'processos.created_at >= ?'],
        )

    def test_extracts_join(self) -> None:
        join = self.analyzer.analyze(QUERY).joins[0]
        self.assertEqual(join.join_type, 'LEFT JOIN')
        self.assertEqual(join.table.table, 'pericias')
        self.assertEqual(
            join.condition.resolved_expression,
            'pericias.processo_id = processos.id',
        )

    def test_resolves_aliases_when_unambiguous(self) -> None:
        structure = self.analyzer.analyze(QUERY)
        aliases = {item.alias: item.table for item in structure.aliases}
        self.assertEqual(aliases, {'p': 'processos', 'pe': 'pericias'})
        self.assertEqual(structure.selected_columns[1].resolved_table, 'processos')

    def test_commit_is_not_a_parse_failure(self) -> None:
        structure = self.analyzer.analyze('COMMIT')
        self.assertEqual(structure.status, 'not_applicable')
        self.assertEqual(structure.statement_type, 'COMMIT')

    def test_invalid_sql_degrades_gracefully(self) -> None:
        structure = self.analyzer.analyze('SELECT value FROM (')
        self.assertEqual(structure.status, 'unavailable')
        self.assertEqual(structure.tables, [])

    def test_truncated_quoted_identifier_degrades_gracefully(self) -> None:
        structure = self.analyzer.analyze(
            'ALTER TABLE events ADD CONSTRAINT '
            '`fk_protocol_routing_events_target_unit_i'
        )
        self.assertEqual(structure.status, 'unavailable')
        self.assertEqual(structure.tables, [])

    def test_output_never_exposes_literal(self) -> None:
        structure = self.analyzer.analyze(
            "SELECT id FROM users WHERE cpf = '12345678900' AND age = 42"
        )
        serialized = structure.model_dump_json()
        self.assertNotIn('12345678900', serialized)
        self.assertNotIn('42', serialized)
        self.assertIn('cpf = ?', serialized)

    def test_correlates_condition_column_with_index_metadata(self) -> None:
        structure = self.analyzer.analyze(QUERY)
        indexes = {
            ('corref', 'processos'): [
                DatabaseIndexMetadata(
                    name='idx_status_created', unique=False, index_type='BTREE',
                    columns=[
                        DatabaseIndexColumn(name='status', position=1),
                        DatabaseIndexColumn(name='created_at', position=2),
                    ],
                )
            ]
        }
        related = self.analyzer.correlate_indexes(structure, indexes, 'corref')
        self.assertEqual({item.column for item in related}, {'status', 'created_at'})
        self.assertTrue(all(item.index_columns == ['status', 'created_at'] for item in related))

    def test_cache_avoids_repeated_parse(self) -> None:
        self.analyzer.analyze(QUERY, 'digest-1')
        self.analyzer.analyze(QUERY, 'digest-1')
        self.assertEqual(self.analyzer.parse_count, 1)


if __name__ == '__main__':
    unittest.main()
