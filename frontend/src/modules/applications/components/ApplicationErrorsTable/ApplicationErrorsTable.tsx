import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatMs, formatNumber } from '../../../../shared/utils/format';
import type { ApplicationError } from '../../models/application.model';
import styles from './ApplicationErrorsTable.module.css';

const columns: TableColumn<ApplicationError>[] = [
  { key: 'status', label: 'Status', sortValue: (row) => row.status, sortType: 'number', render: (row) => <HttpStatusBadge status={row.status} /> },
  { key: 'method', label: 'Método', sortValue: (row) => row.method, render: (row) => row.method },
  {
    key: 'endpoint',
    label: 'Endpoint',
    sortValue: (row) => row.endpoint,
    render: (row) => <code className={row.status >= 500 ? styles.serverError : undefined}>{row.endpoint}</code>,
  },
  { key: 'count', label: 'Quantidade', numeric: true, sortValue: (row) => row.count, sortType: 'number', render: (row) => formatNumber(row.count) },
  { key: 'last', label: 'Última ocorrência', sortValue: (row) => row.last_seen, sortType: 'date', render: (row) => formatDateTime(row.last_seen) },
  { key: 'latency', label: 'Latência média', numeric: true, sortValue: (row) => row.average_latency_ms, sortType: 'number', render: (row) => formatMs(row.average_latency_ms) },
];

export function ApplicationErrorsTable({ errors }: { errors: readonly ApplicationError[] }) {
  return (
    <DataTable
      columns={columns}
      sortable
      rows={errors}
      rowKey={(row) => `${row.status}:${row.method}:${row.endpoint}`}
      caption='Erros mais frequentes nas últimas 24 horas'
    />
  );
}
