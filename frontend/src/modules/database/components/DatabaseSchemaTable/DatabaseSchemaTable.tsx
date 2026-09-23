import { formatNumber } from '../../../../shared/utils/format';
import { formatBytes } from '../../helpers/database-format';
import type { DatabaseSchemaItem } from '../../queries/get-database-schemas/get-database-schemas.model';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';
import { DatabaseSortableHeader } from '../DatabaseSortableHeader/DatabaseSortableHeader';

type Sort = 'schema' | 'tables' | 'data_bytes' | 'index_bytes' | 'total_bytes' | 'data_free_bytes';

export function DatabaseSchemaTable({ schemas, sort, direction, onSort, onSelect }: {
  schemas: readonly DatabaseSchemaItem[];
  sort: Sort;
  direction: 'asc' | 'desc';
  onSort: (field: Sort) => void;
  onSelect: (schema: DatabaseSchemaItem) => void;
}) {
  return <div className={styles.scroll} role='region' aria-label='Bancos visíveis' tabIndex={0}>
    <table className={styles.table}>
      <caption>Bancos acessíveis ao usuário de monitoramento</caption>
      <thead><tr>
        <DatabaseSortableHeader field='schema' current={sort} direction={direction} onSort={onSort}>Banco</DatabaseSortableHeader>
        <DatabaseSortableHeader field='tables' current={sort} direction={direction} onSort={onSort} numeric>Tabelas</DatabaseSortableHeader>
        <DatabaseSortableHeader field='data_bytes' current={sort} direction={direction} onSort={onSort} numeric>Dados</DatabaseSortableHeader>
        <DatabaseSortableHeader field='index_bytes' current={sort} direction={direction} onSort={onSort} numeric>Índices</DatabaseSortableHeader>
        <DatabaseSortableHeader field='total_bytes' current={sort} direction={direction} onSort={onSort} numeric>Total</DatabaseSortableHeader>
        <DatabaseSortableHeader field='data_free_bytes' current={sort} direction={direction} onSort={onSort} numeric>Livre</DatabaseSortableHeader>
        <th scope='col' className={styles.numeric}>% monitorado</th>
      </tr></thead>
      <tbody>{schemas.map((row) => <tr key={row.schema}>
        <td><button type='button' className={styles.linkButton} onClick={() => onSelect(row)}><code>{row.schema}</code></button></td>
        <td className={styles.numeric}>{formatNumber(row.tables)}</td>
        <td className={styles.numeric}>{formatBytes(row.data_bytes)}</td>
        <td className={styles.numeric}>{formatBytes(row.index_bytes)}</td>
        <td className={styles.numeric}>{formatBytes(row.total_bytes)}</td>
        <td className={styles.numeric}>{formatBytes(row.data_free_bytes)}</td>
        <td className={styles.numeric}>{row.relative_percent === null ? '—' : `${row.relative_percent}%`}</td>
      </tr>)}</tbody>
    </table>
  </div>;
}
