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
    render: (row) => (
      <StatusBadge tone={row.method === 'GET' ? 'info' : 'success'} dot={false}>
        {row.method}
      </StatusBadge>
    ),
  },
  {
    key: 'path',
    label: 'Endpoint',
    render: (row) => <code className={styles.path}>{row.endpoint}</code>,
  },
  {
    key: 'requests',
    label: 'Requests',
    numeric: true,
    render: (row) => formatNumber(row.requests),
  },
  {
    key: 'average',
    label: 'Média',
    numeric: true,
    render: (row) => formatMs(row.average_ms),
  },
  {
    key: 'p90',
    label: 'P90',
    numeric: true,
    render: (row) => formatMs(row.p90_ms),
  },
  {
    key: 'p95',
    label: 'P95',
    numeric: true,
    render: (row) => formatMs(row.p95_ms),
  },
  {
    key: 'p99',
    label: 'P99',
    numeric: true,
    render: (row) => formatMs(row.p99_ms),
  },
  { key: '4xx', label: '4xx', numeric: true, render: (row) => row['4xx'] },
  { key: '5xx', label: '5xx', numeric: true, render: (row) => row['5xx'] },
  {
    key: 'error-rate',
    label: 'Erro %',
    numeric: true,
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
    <DataTable
      columns={columns}
      rows={endpoints}
      rowKey={(row) => `${row.method}:${row.endpoint}`}
      caption={caption}
    />
  );
}
