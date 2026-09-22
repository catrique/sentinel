import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatMs } from '../../../../shared/utils/format';
import type { RecentRequest } from '../../queries/get-recent-requests/get-recent-requests.model';
import styles from './RequestTable.module.css';

const columns: TableColumn<RecentRequest>[] = [
  {
    key: 'time',
    label: 'Hora',
    render: (row) => (
      <code>
        {new Intl.DateTimeFormat('pt-BR', { timeStyle: 'medium' }).format(
          new Date(row.timestamp),
        )}
      </code>
    ),
  },
  { key: 'app', label: 'Sistema', render: (row) => row.application },
  { key: 'ip', label: 'IP', render: (row) => <code>{row.ip ?? '—'}</code> },
  {
    key: 'method',
    label: 'Método',
    render: (row) => (
      <StatusBadge tone='neutral' dot={false}>
        {row.method}
      </StatusBadge>
    ),
  },
  {
    key: 'endpoint',
    label: 'Endpoint',
    render: (row) => <code className={styles.endpoint}>{row.path}</code>,
  },
  {
    key: 'status',
    label: 'Status',
    render: (row) => <HttpStatusBadge status={row.status} />,
  },
  {
    key: 'latency',
    label: 'Latência',
    numeric: true,
    render: (row) => (
      <span className={row.latency_ms >= 800 ? styles.slow : undefined}>
        {formatMs(row.latency_ms)}
      </span>
    ),
  },
  {
    key: 'upstream-latency',
    label: 'Upstream',
    numeric: true,
    render: (row) =>
      row.upstream_latency_ms === null
        ? '—'
        : formatMs(row.upstream_latency_ms),
  },
];
export function RequestTable({
  records,
}: {
  records: readonly RecentRequest[];
}) {
  return (
    <DataTable
      columns={columns}
      rows={records}
      rowKey={(row) =>
        `${row.timestamp}-${row.ip}-${row.method}-${row.path}-${row.status}`
      }
      caption='Requisições recentes coletadas do Nginx'
    />
  );
}
