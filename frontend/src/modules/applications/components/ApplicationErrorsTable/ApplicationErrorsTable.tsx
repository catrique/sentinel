import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatMs, formatNumber } from '../../../../shared/utils/format';
import type { ApplicationError } from '../../models/application.model';
import styles from './ApplicationErrorsTable.module.css';

const columns: TableColumn<ApplicationError>[] = [
  { key: 'status', label: 'Status', render: (row) => <HttpStatusBadge status={row.status} /> },
  { key: 'method', label: 'Método', render: (row) => row.method },
  {
    key: 'endpoint',
    label: 'Endpoint',
    render: (row) => <code className={row.status >= 500 ? styles.serverError : undefined}>{row.endpoint}</code>,
  },
  { key: 'count', label: 'Quantidade', numeric: true, render: (row) => formatNumber(row.count) },
  { key: 'last', label: 'Última ocorrência', render: (row) => formatDateTime(row.last_seen) },
  { key: 'latency', label: 'Latência média', numeric: true, render: (row) => formatMs(row.average_latency_ms) },
];

export function ApplicationErrorsTable({ errors }: { errors: readonly ApplicationError[] }) {
  return (
    <DataTable
      columns={columns}
      rows={errors}
      rowKey={(row) => `${row.status}:${row.method}:${row.endpoint}`}
      caption='Erros mais frequentes nas últimas 24 horas'
    />
  );
}
