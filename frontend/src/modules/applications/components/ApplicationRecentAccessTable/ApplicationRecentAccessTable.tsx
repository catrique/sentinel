import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatMs } from '../../../../shared/utils/format';
import type { ApplicationRecentAccess } from '../../models/application.model';
import styles from './ApplicationRecentAccessTable.module.css';

const columns: TableColumn<ApplicationRecentAccess>[] = [
  {
    key: 'time',
    label: 'Horário',
    render: (row) => (
      <time dateTime={row.timestamp} title={formatDateTime(row.timestamp)}>
        {formatDateTime(row.timestamp, { dateStyle: undefined })}
      </time>
    ),
  },
  {
    key: 'ip',
    label: 'IP',
    render: (row) => <code>{row.client_ip ?? '—'}</code>,
  },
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
    render: (row) => <code className={styles.endpoint}>{row.endpoint}</code>,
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
    render: (row) => formatMs(row.latency_ms),
  },
];

export function ApplicationRecentAccessTable({
  accesses,
}: {
  accesses: readonly ApplicationRecentAccess[];
}) {
  return (
    <DataTable
      columns={columns}
      rows={accesses}
      rowKey={(row) =>
        `${row.timestamp}:${row.client_ip ?? 'unknown'}:${row.method}:${row.endpoint}:${row.status}`
      }
      caption='Acessos recentes desta aplicação'
    />
  );
}
