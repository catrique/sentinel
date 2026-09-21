import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatMs } from '../../../../shared/utils/format';
import type { RequestRecord } from '../../models/request.model';
import styles from './RequestTable.module.css';

const columns: TableColumn<RequestRecord>[] = [
  { key: 'time', label: 'Hora', render: (row) => <code>{row.time}</code> },
  { key: 'app', label: 'Sistema', render: (row) => row.application },
  { key: 'ip', label: 'IP', render: (row) => <code>{row.ip}</code> },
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
    render: (row) => (
      <span className={row.latency >= 800 ? styles.slow : undefined}>
        {formatMs(row.latency)}
      </span>
    ),
  },
];
export function RequestTable({
  records,
}: {
  records: readonly RequestRecord[];
}) {
  return (
    <DataTable
      columns={columns}
      rows={records}
      rowKey={(row) => row.id}
      caption='Requisições — amostra demonstrativa'
    />
  );
}
