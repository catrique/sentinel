import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import type { DatabaseProcessItem } from '../../queries/get-database-processes/get-database-processes.model';
import styles from './DatabaseProcessTable.module.css';

const columns: TableColumn<DatabaseProcessItem>[] = [
  { key: 'id', label: 'ID', numeric: true, render: (row) => row.id },
  { key: 'user', label: 'Usuário', render: (row) => row.user },
  { key: 'database', label: 'Banco', render: (row) => row.database ?? '—' },
  { key: 'command', label: 'Comando', render: (row) => row.command },
  { key: 'time', label: 'Tempo', numeric: true, render: (row) => row.running_seconds === null ? '—' : `${row.running_seconds}s` },
  { key: 'state', label: 'Estado', render: (row) => row.state ?? '—' },
  { key: 'query', label: 'Query preview', render: (row) => <code className={styles.preview}>{row.query_preview ?? '—'}</code> },
];

export function DatabaseProcessTable({ processes }: { processes: readonly DatabaseProcessItem[] }) {
  return <DataTable columns={columns} rows={processes} rowKey={(row) => String(row.id)} caption='Queries em execução com literais removidos e preview limitado' />;
}
