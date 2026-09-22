import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatMs, formatPercent } from '../../../../shared/utils/format';
import type { EndpointStatistic } from '../../queries/get-endpoint-statistics/get-endpoint-statistics.model';
import styles from './EndpointStatisticsTable.module.css';

const columns: TableColumn<EndpointStatistic>[] = [
  { key: 'app', label: 'Sistema', render: (row) => row.application_name },
  {
    key: 'method',
    label: 'Método',
    render: (row) => (
      <StatusBadge dot={false} tone='neutral'>
        {row.method}
      </StatusBadge>
    ),
  },
  {
    key: 'endpoint',
    label: 'Endpoint',
    render: (row) => <code className={styles.endpoint}>{row.endpoint}</code>,
  },
  { key: 'requests', label: 'Requests', numeric: true, render: (row) => row.requests },
  { key: 'average', label: 'Média', numeric: true, render: (row) => formatMs(row.average_ms) },
  { key: 'p90', label: 'P90', numeric: true, render: (row) => formatMs(row.p90_ms) },
  { key: 'p95', label: 'P95', numeric: true, render: (row) => formatMs(row.p95_ms) },
  { key: 'p99', label: 'P99', numeric: true, render: (row) => formatMs(row.p99_ms) },
  { key: '4xx', label: '4xx', numeric: true, render: (row) => row['4xx'] },
  { key: '5xx', label: '5xx', numeric: true, render: (row) => row['5xx'] },
  {
    key: 'error-rate',
    label: 'Erro %',
    numeric: true,
    render: (row) => (
      <span className={row.error_rate_percent > 5 ? styles.warning : undefined}>
        {formatPercent(row.error_rate_percent)}
      </span>
    ),
  },
];

export function EndpointStatisticsTable({
  items,
}: {
  items: readonly EndpointStatistic[];
}) {
  return (
    <DataTable
      columns={columns}
      rows={items}
      rowKey={(row) =>
        `${row.application_id ?? 'unknown'}-${row.method}-${row.endpoint}`
      }
      caption='Estatísticas por sistema e endpoint normalizado'
    />
  );
}
