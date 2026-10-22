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

const columns = (detailsAvailable: boolean): TableColumn<Application>[] => [
  {
    key: 'name',
    label: 'Aplicação',
    render: (app) => detailsAvailable ? (
      <Link className={styles.name} to={`/applications/${app.id}`}>
        <span>
          {app.name}
          <small>{app.runtime_status === 'unknown' ? 'Runtime desconhecido' : app.request_telemetry_status !== 'active' ? 'Coleta HTTP indisponível' : app.requests_today === 0 ? 'Sem requisições hoje' : app.domains?.[0] ?? 'Monitoramento ativo'}</small>
        </span>
        <ArrowUpRight size={13} aria-hidden='true' />
      </Link>
    ) : <span className={styles.name}><span>{app.name}<small>Detalhes remotos indisponíveis</small></span></span>,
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
      <span title={app.request_telemetry_status !== 'active' ? telemetryTitle : app.requests_today === 0 ? 'Coleta ativa; sem requisições no período' : undefined}>
        {formatNumber(app.requests_today)}
      </span>
    ),
  },
  {
    key: 'popular',
    label: 'Uso em 7 dias',
    numeric: true,
    render: (app) => formatNumber(app.popularity_requests_last_7_days ?? null),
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
    label: 'Erros 5xx',
    numeric: true,
    render: (app) => (
      <span title={app.request_telemetry_status === 'active' ? undefined : telemetryTitle}>
        {formatNumber(app['5xx'])}
      </span>
    ),
  },
  {
    key: 'restarts',
    label: 'Restarts',
    numeric: true,
    render: (app) => <span className={app.restart_count > 0 ? styles.warning : undefined} title={app.restart_count > 0 ? 'Reinícios observados pelo runtime' : undefined}>{formatNumber(app.restart_count)}</span>,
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
];
export function ApplicationTable({
  applications,
  detailsAvailable = true,
}: {
  applications: readonly Application[];
  detailsAvailable?: boolean;
}) {
  return (
    <DataTable
      columns={columns(detailsAvailable)}
      rows={applications}
      rowKey={(app) => app.id}
      caption='Aplicações descobertas no servidor'
    />
  );
}
