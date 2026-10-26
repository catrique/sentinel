import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatMs, formatNumber } from '../../../../shared/utils/format';
import type { Endpoint } from '../../models/application.model';
import styles from './EndpointTable.module.css';

const columns: TableColumn<Endpoint>[] = [
  {
    key: 'method',
    label: 'Método',
    sortValue: (row) => row.method,
    render: (row) => (
      <StatusBadge tone={row.method === 'GET' ? 'info' : 'success'} dot={false}>
        {row.method}
      </StatusBadge>
    ),
  },
  {
    key: 'path',
    label: 'Endpoint',
    sortValue: (row) => row.endpoint,
    render: (row) => <code className={styles.path}>{row.endpoint}</code>,
  },
  {
    key: 'requests',
    label: 'Requests',
    numeric: true,
    sortValue: (row) => row.requests, sortType: 'number',
    render: (row) => formatNumber(row.requests),
  },
  {
    key: 'average',
    label: 'Média',
    numeric: true,
    sortValue: (row) => row.average_ms, sortType: 'number',
    render: (row) => formatMs(row.average_ms),
  },
  {
    key: 'p90',
    label: 'P90',
    numeric: true,
    sortValue: (row) => row.p90_ms, sortType: 'number',
    render: (row) => formatMs(row.p90_ms),
  },
  {
    key: 'p95',
    label: 'P95',
    numeric: true,
    sortValue: (row) => row.p95_ms, sortType: 'number',
    render: (row) => formatMs(row.p95_ms),
  },
  {
    key: 'p99',
    label: 'P99',
    numeric: true,
    sortValue: (row) => row.p99_ms, sortType: 'number',
    render: (row) => formatMs(row.p99_ms),
  },
  { key: '4xx', label: '4xx', numeric: true, sortValue: (row) => row.client_errors, sortType: 'number', render: (row) => row.client_errors },
  { key: '5xx', label: '5xx', numeric: true, sortValue: (row) => row.server_errors, sortType: 'number', render: (row) => row.server_errors },
  {
    key: 'error-rate',
    label: 'Erro %',
    numeric: true,
    sortValue: (row) => row.error_rate_percent, sortType: 'number',
    render: (row) => `${formatNumber(row.error_rate_percent)}%`,
  },
];
export function EndpointTable({
  endpoints,
  caption = 'Endpoints mais usados nas últimas 24 horas',
}: {
  endpoints: readonly Endpoint[];
  caption?: string;
}) {
  return (
    <div className={styles.tableRegion}>
    <DataTable
      columns={columns}
      sortable
      rows={endpoints}
      rowKey={(row) => `${row.method}:${row.endpoint}`}
      caption={caption}
    />
    </div>
  );
}
