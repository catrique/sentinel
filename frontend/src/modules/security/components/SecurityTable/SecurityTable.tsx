import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import type { SecuritySource } from '../../models/security.model';
import styles from './SecurityTable.module.css';

const columns: TableColumn<SecuritySource>[] = [
  { key: 'ip', label: 'IP', render: (row) => <code>{row.ip}</code> },
  {
    key: 'score',
    label: 'Score',
    numeric: true,
    render: (row) => (
      <span className={row.score >= 75 ? styles.high : styles.medium}>
        {row.score}
      </span>
    ),
  },
  {
    key: 'requests',
    label: 'Requests',
    numeric: true,
    render: (row) => row.requests,
  },
  { key: '404', label: '404', numeric: true, render: (row) => row.notFound },
  { key: '403', label: '403', numeric: true, render: (row) => row.forbidden },
  { key: 'seen', label: 'Último acesso', render: (row) => row.lastSeen },
  {
    key: 'status',
    label: 'Status',
    render: (row) => (
      <StatusBadge tone={row.blocked ? 'danger' : 'warning'}>
        {row.blocked ? 'Bloqueado' : 'Em observação'}
      </StatusBadge>
    ),
  },
];
export function SecurityTable({
  sources,
}: {
  sources: readonly SecuritySource[];
}) {
  return (
    <DataTable
      columns={columns}
      rows={sources}
      rowKey={(row) => row.ip}
      caption='Origens suspeitas — dados fictícios'
    />
  );
}
