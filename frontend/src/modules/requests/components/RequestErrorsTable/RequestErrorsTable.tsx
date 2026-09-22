import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatMs } from '../../../../shared/utils/format';
import type { RequestErrorStatistic } from '../../queries/get-request-errors/get-request-errors.model';
import styles from './RequestErrorsTable.module.css';

const columns: TableColumn<RequestErrorStatistic>[] = [
  { key: 'status', label: 'Status', render: (row) => <HttpStatusBadge status={row.status} /> },
  { key: 'app', label: 'Sistema', render: (row) => row.application_name },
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
  { key: 'count', label: 'Quantidade', numeric: true, render: (row) => row.count },
  { key: 'last', label: 'Última ocorrência', render: (row) => formatDateTime(row.last_seen) },
  {
    key: 'latency',
    label: 'Latência média',
    numeric: true,
    render: (row) => formatMs(row.average_latency_ms),
  },
];

export function RequestErrorsTable({
  items,
}: {
  items: readonly RequestErrorStatistic[];
}) {
  return (
    <div className={styles.wrapper}>
      <DataTable
        columns={columns}
        rows={items}
        rowKey={(row) =>
          `${row.application_id ?? 'unknown'}-${row.method}-${row.endpoint}-${row.status}`
        }
        caption='Erros HTTP agrupados por sistema, método, endpoint e status'
      />
    </div>
  );
}
