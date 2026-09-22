import { AnalyticsTable } from '../RequestAnalytics/AnalyticsTable';
import type { EndpointSortField, EndpointSortState } from '../../models/request-analytics.model';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatMs, formatPercent } from '../../../../shared/utils/format';
import type { EndpointStatistic } from '../../queries/get-endpoint-statistics/get-endpoint-statistics.model';
import styles from './EndpointStatisticsTable.module.css';

const columns: (TableColumn<EndpointStatistic> & { key: EndpointSortField })[] = [
  { key: 'application_name', label: 'Sistema', render: (row) => <span className={styles.application} title={row.application_name}>{row.application_name}</span> },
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
    render: (row) => <code className={styles.endpoint} title={row.endpoint}>{row.endpoint}</code>,
  },
  { key: 'requests', label: 'Requests', numeric: true, render: (row) => row.requests },
  { key: 'average_ms', label: 'Média', numeric: true, render: (row) => formatMs(row.average_ms) },
  { key: 'p90_ms', label: 'P90', numeric: true, render: (row) => formatMs(row.p90_ms) },
  { key: 'p95_ms', label: 'P95', numeric: true, render: (row) => formatMs(row.p95_ms) },
  { key: 'p99_ms', label: 'P99', numeric: true, render: (row) => formatMs(row.p99_ms) },
  { key: '4xx', label: '4xx', numeric: true, render: (row) => row['4xx'] },
  { key: '5xx', label: '5xx', numeric: true, render: (row) => row['5xx'] },
  {
    key: 'error_rate_percent',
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
  sort, onSort, page,
}: {
  items: readonly EndpointStatistic[];
  sort: EndpointSortState;
  onSort: (field: EndpointSortField) => void;
  page: number;
}) {
  return (
    <AnalyticsTable
      sort={sort} onSort={onSort} page={page}
      columns={columns}
      rows={items}
      rowKey={(row) =>
        `${row.application_id ?? 'unknown'}-${row.method}-${row.endpoint}`
      }
      caption='Estatísticas por sistema e endpoint normalizado'
    />
  );
}
