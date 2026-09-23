import { formatNumber } from '../../../../shared/utils/format';
import { formatBytes } from '../../helpers/database-format';
import type { DatabaseTableItem } from '../../queries/get-database-tables/get-database-tables.model';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';
import { DatabaseSortableHeader } from '../DatabaseSortableHeader/DatabaseSortableHeader';

export type DatabaseTableSort = 'schema' | 'table' | 'engine' | 'rows_estimate' | 'data_bytes' | 'index_bytes' | 'total_bytes' | 'data_free_bytes';

export function DatabaseTableTable({ tables, sort, direction, onSort, onSelect }: {
  tables: readonly DatabaseTableItem[];
  sort: DatabaseTableSort;
  direction: 'asc' | 'desc';
  onSort: (field: DatabaseTableSort) => void;
  onSelect: (schema: string, table: string) => void;
}) {
  return <div className={styles.scroll} role='region' aria-label='Catálogo de tabelas' tabIndex={0}>
    <table className={styles.table}>
      <caption>Tabelas visíveis; linhas InnoDB são estimativas</caption>
      <thead><tr>
        <DatabaseSortableHeader field='schema' current={sort} direction={direction} onSort={onSort}>Banco</DatabaseSortableHeader>
        <DatabaseSortableHeader field='table' current={sort} direction={direction} onSort={onSort}>Tabela</DatabaseSortableHeader>
        <DatabaseSortableHeader field='engine' current={sort} direction={direction} onSort={onSort}>Engine</DatabaseSortableHeader>
        <DatabaseSortableHeader field='rows_estimate' current={sort} direction={direction} onSort={onSort} numeric>Linhas estimadas</DatabaseSortableHeader>
        <DatabaseSortableHeader field='data_bytes' current={sort} direction={direction} onSort={onSort} numeric>Dados</DatabaseSortableHeader>
        <DatabaseSortableHeader field='index_bytes' current={sort} direction={direction} onSort={onSort} numeric>Índices</DatabaseSortableHeader>
        <DatabaseSortableHeader field='total_bytes' current={sort} direction={direction} onSort={onSort} numeric>Total</DatabaseSortableHeader>
        <DatabaseSortableHeader field='data_free_bytes' current={sort} direction={direction} onSort={onSort} numeric>Livre</DatabaseSortableHeader>
        <th scope='col'>Atividade</th>
      </tr></thead>
      <tbody>{tables.map((row) => <tr key={`${row.schema}.${row.table}`}>
        <td>{row.schema}</td><td><button type='button' className={styles.linkButton} onClick={() => onSelect(row.schema, row.table)}><code>{row.table}</code></button></td>
        <td>{row.engine ?? '—'}</td>
        <td className={styles.numeric}>{row.rows_estimate === null ? '—' : formatNumber(row.rows_estimate)}</td>
        <td className={styles.numeric}>{formatBytes(row.data_bytes)}</td>
        <td className={styles.numeric}>{formatBytes(row.index_bytes)}</td>
        <td className={styles.numeric}>{formatBytes(row.total_bytes)}</td>
        <td className={styles.numeric}>{formatBytes(row.data_free_bytes)}</td>
        <td><button type='button' className={styles.actionButton} onClick={() => onSelect(row.schema, row.table)}>Ver detalhes</button></td>
      </tr>)}</tbody>
    </table>
  </div>;
}
