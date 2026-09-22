import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { formatNumber } from '../../../../shared/utils/format';
import { formatBytes } from '../../helpers/database-format';
import type { DatabaseTableItem } from '../../queries/get-database-tables/get-database-tables.model';
import styles from './DatabaseTableTable.module.css';

const columns: TableColumn<DatabaseTableItem>[] = [
  { key: 'schema', label: 'Banco', render: (row) => row.schema },
  { key: 'table', label: 'Tabela', render: (row) => <code className={styles.name}>{row.table}</code> },
  { key: 'engine', label: 'Engine', render: (row) => row.engine ?? '—' },
  { key: 'rows', label: 'Linhas estimadas', numeric: true, render: (row) => row.rows_estimate === null ? '—' : formatNumber(row.rows_estimate) },
  { key: 'data', label: 'Dados', numeric: true, render: (row) => formatBytes(row.data_bytes) },
  { key: 'indexes', label: 'Índices', numeric: true, render: (row) => formatBytes(row.index_bytes) },
  { key: 'total', label: 'Total', numeric: true, render: (row) => formatBytes(row.total_bytes) },
];

export function DatabaseTableTable({ tables }: { tables: readonly DatabaseTableItem[] }) {
  return <DataTable columns={columns} rows={tables} rowKey={(row) => `${row.schema}.${row.table}`} caption='Maiores tabelas por tamanho total; linhas InnoDB são estimativas' />;
}
