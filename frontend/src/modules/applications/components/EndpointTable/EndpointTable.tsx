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
    render: (row) => <code className={styles.path}>{row.path}</code>,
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
    render: (row) => formatMs(row.average),
  },
  {
    key: 'p90',
    label: 'P90',
    numeric: true,
    render: (row) => formatMs(row.p90),
  },
  {
    key: 'p95',
    label: 'P95',
    numeric: true,
    render: (row) => formatMs(row.p95),
  },
  {
    key: 'p99',
    label: 'P99',
    numeric: true,
    render: (row) => formatMs(row.p99),
  },
  { key: '4xx', label: '4xx', numeric: true, render: (row) => row.errors4xx },
  { key: '5xx', label: '5xx', numeric: true, render: (row) => row.errors5xx },
];
export function EndpointTable({
  endpoints,
}: {
  endpoints: readonly Endpoint[];
}) {
  return (
    <DataTable
      columns={columns}
      rows={endpoints}
      rowKey={(row) => row.id}
      caption='Endpoints do sistema — dados demonstrativos'
    />
  );
}
