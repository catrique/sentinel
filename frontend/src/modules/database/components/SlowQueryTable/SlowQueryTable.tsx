import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { formatMs } from '../../../../shared/utils/format';
import type { SlowQuery } from '../../models/database.model';
import styles from './SlowQueryTable.module.css';
const columns: TableColumn<SlowQuery>[] = [
  { key: 'app', label: 'Sistema', render: (row) => row.application },
  {
    key: 'time',
    label: 'Tempo',
    numeric: true,
    render: (row) => (
      <span className={styles.duration}>{formatMs(row.duration)}</span>
    ),
  },
  { key: 'type', label: 'Tipo', render: (row) => <code>{row.type}</code> },
  {
    key: 'date',
    label: 'Executada em',
    render: (row) => <code>{row.executedAt}</code>,
  },
];
export function SlowQueryTable({ queries }: { queries: readonly SlowQuery[] }) {
  return (
    <DataTable
      columns={columns}
      rows={queries}
      rowKey={(row) => row.id}
      caption='Queries lentas — sem conteúdo SQL'
    />
  );
}
