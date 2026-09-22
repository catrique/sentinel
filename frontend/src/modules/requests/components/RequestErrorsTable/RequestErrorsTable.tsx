import { AnalyticsTable } from '../RequestAnalytics/AnalyticsTable';
import type { ErrorSortField, ErrorSortState } from '../../models/request-analytics.model';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatMs } from '../../../../shared/utils/format';
import type { RequestErrorStatistic } from '../../queries/get-request-errors/get-request-errors.model';
import styles from './RequestErrorsTable.module.css';

const columns: (TableColumn<RequestErrorStatistic> & { key: ErrorSortField })[] = [
  { key: 'status', label: 'Status', render: (row) => <HttpStatusBadge status={row.status} /> },
  { key: 'application_name', label: 'Sistema', render: (row) => <span className={styles.application} title={row.application_name}>{row.application_name}</span> },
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
    render: (row) => <code className={styles.endpoint} title={row.endpoint}>{row.endpoint}</code>,
  },
  { key: 'count', label: 'Quantidade', numeric: true, render: (row) => row.count },
  { key: 'last_seen', label: 'Última ocorrência', render: (row) => <time dateTime={row.last_seen}>{formatDateTime(row.last_seen)}</time> },
  {
    key: 'average_latency_ms',
    label: 'Latência média',
    numeric: true,
    render: (row) => formatMs(row.average_latency_ms),
  },
];

export function RequestErrorsTable({
  items,
  sort, onSort, page,
}: {
  items: readonly RequestErrorStatistic[];
  sort: ErrorSortState;
  onSort: (field: ErrorSortField) => void;
  page: number;
}) {
  return (
    <div className={styles.wrapper}>
      <AnalyticsTable
        sort={sort} onSort={onSort} page={page}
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
