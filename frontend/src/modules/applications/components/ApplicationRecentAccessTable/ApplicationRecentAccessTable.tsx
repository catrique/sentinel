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
    sortValue: (row) => row.timestamp, sortType: 'date',
    render: (row) => (
      <time dateTime={row.timestamp} title={formatDateTime(row.timestamp)}>
        {formatDateTime(row.timestamp, { dateStyle: undefined })}
      </time>
    ),
  },
  {
    key: 'ip',
    label: 'IP',
    sortValue: (row) => row.client_ip,
    render: (row) => <code>{row.client_ip ?? '—'}</code>,
  },
  {
    key: 'method',
    label: 'Método',
    sortValue: (row) => row.method,
    render: (row) => (
      <StatusBadge tone='neutral' dot={false}>
        {row.method}
      </StatusBadge>
    ),
  },
  {
    key: 'endpoint',
    label: 'Endpoint',
    sortValue: (row) => row.endpoint,
    render: (row) => <code className={styles.endpoint}>{row.endpoint}</code>,
  },
  {
    key: 'status',
    label: 'Status',
    sortValue: (row) => row.status, sortType: 'number',
    render: (row) => <HttpStatusBadge status={row.status} />,
  },
  {
    key: 'latency',
    label: 'Latência',
    numeric: true,
    sortValue: (row) => row.latency_ms, sortType: 'number',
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
      sortable
      rows={accesses}
      rowKey={(row) =>
        `${row.timestamp}:${row.client_ip ?? 'unknown'}:${row.method}:${row.endpoint}:${row.status}`
      }
      caption='Acessos recentes desta aplicação'
    />
  );
}
