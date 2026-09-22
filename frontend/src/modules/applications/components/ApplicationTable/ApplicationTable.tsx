import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import {
  formatMs,
  formatNumber,
  formatPercent,
} from '../../../../shared/utils/format';
import {
  formatBytes,
  formatOptionalDate,
} from '../../helpers/application-format';
import type { Application } from '../../models/application.model';
import { ApplicationStatus } from '../ApplicationStatus/ApplicationStatus';
import styles from './ApplicationTable.module.css';

const columns: TableColumn<Application>[] = [
  {
    key: 'name',
    label: 'Sistema',
    render: (app) => (
      <Link className={styles.name} to={`/applications/${app.id}`}>
        <span>
          {app.name}
          <small>{app.runtime_status === 'not_monitored' ? 'Sem runtime configurado' : 'Monitoramento em tempo real'}</small>
        </span>
        <ArrowUpRight size={13} aria-hidden='true' />
      </Link>
    ),
  },
  {
    key: 'status',
    label: 'Status',
    render: (app) => <ApplicationStatus status={app.status} />,
  },
  {
    key: 'cpu',
    label: 'CPU',
    numeric: true,
    render: (app) => formatPercent(app.cpu_percent),
  },
  {
    key: 'ram',
    label: 'RAM',
    numeric: true,
    render: (app) => formatBytes(app.memory_bytes),
  },
  {
    key: 'requests',
    label: 'Requests hoje',
    numeric: true,
    render: (app) => formatNumber(app.requests_today),
  },
  {
    key: 'p95',
    label: 'P95',
    numeric: true,
    render: (app) => (
      <span className={app.status === 'degraded' ? styles.warning : undefined}>
        {formatMs(app.p95_ms)}
      </span>
    ),
  },
  {
    key: 'errors',
    label: 'Erros',
    numeric: true,
    render: (app) => formatPercent(app.error_rate_percent),
  },
  {
    key: 'last',
    label: 'Último acesso',
    render: (app) => formatOptionalDate(app.last_access_at),
  },
];
export function ApplicationTable({
  applications,
}: {
  applications: readonly Application[];
}) {
  return (
    <DataTable
      columns={columns}
      rows={applications}
      rowKey={(app) => app.id}
      caption='Sistemas configurados no servidor'
    />
  );
}
