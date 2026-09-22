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
  formatRelativeDate,
} from '../../helpers/application-format';
import type { Application } from '../../models/application.model';
import { ApplicationStatus } from '../ApplicationStatus/ApplicationStatus';
import styles from './ApplicationTable.module.css';

const telemetryTitle = 'Telemetria HTTP indisponível';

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
    render: (app) => (
      <span title={app.request_telemetry_status === 'active' ? undefined : telemetryTitle}>
        {formatNumber(app.requests_today)}
      </span>
    ),
  },
  {
    key: 'p95',
    label: 'P95',
    numeric: true,
    render: (app) => (
      <span className={app.status === 'degraded' ? styles.warning : undefined}>
        <span title={app.request_telemetry_status === 'active' ? undefined : telemetryTitle}>
          {formatMs(app.p95_ms)}
        </span>
      </span>
    ),
  },
  {
    key: 'errors',
    label: 'Erros',
    numeric: true,
    render: (app) => (
      <span title={app.request_telemetry_status === 'active' ? undefined : telemetryTitle}>
        {formatPercent(app.error_rate_percent)}
      </span>
    ),
  },
  {
    key: 'restarts',
    label: 'Restarts',
    numeric: true,
    render: (app) => formatNumber(app.restart_count),
  },
  {
    key: 'last',
    label: 'Último acesso',
    render: (app) => (
      <time
        dateTime={app.last_access_at ?? undefined}
        title={
          app.last_access_at
            ? formatOptionalDate(app.last_access_at)
            : app.request_telemetry_status === 'active'
              ? undefined
              : telemetryTitle
        }
      >
        {formatRelativeDate(app.last_access_at)}
      </time>
    ),
  },
  {
    key: 'last-ip',
    label: 'Último IP',
    render: (app) => (
      <code title={app.last_access_ip ?? undefined}>
        {app.last_access_ip ?? '—'}
      </code>
    ),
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
