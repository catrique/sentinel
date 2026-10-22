import { ChevronRight, CircleHelp, Server } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatNumber, formatPercent } from '../../../../shared/utils/format';
import { formatBytes, formatOptionalDate, formatRelativeDate } from '../../helpers/application-format';
import type { Application } from '../../models/application.model';
import styles from './ApplicationTable.module.css';

function runtimeStatus(app: Application) {
  if (app.runtime_status === 'online') return { label: 'Online', tone: 'success' as const };
  if (app.runtime_status === 'offline') return { label: 'Offline confirmado', tone: 'danger' as const };
  if (app.runtime_status === 'degraded') return { label: 'Degradado', tone: 'warning' as const };
  if (app.runtime_status === 'not_detected') return { label: 'Sem runtime', tone: 'warning' as const };
  return { label: 'Não verificável', tone: 'neutral' as const };
}

function ApplicationName({ app, detailsAvailable }: { app: Application; detailsAvailable: boolean }) {
  const route = app.base_route ?? app.routes?.find((value) => !value.startsWith('~') && !value.startsWith('^'));
  const runtime = app.sources?.filter((source) => ['pm2', 'docker', 'systemd', 'manual'].includes(source.toLowerCase())).join(' + ');
  const subtitle = [app.host ?? app.domains?.[0], route, runtime, app.discovery_source ?? app.sources?.join(', ')].filter(Boolean).join(' · ');
  return <span className={styles.identity}>
    {detailsAvailable ? <Link className={styles.nameLink} to={`/applications/${app.id}`}><strong>{app.display_name ?? app.name}</strong></Link> : <strong>{app.display_name ?? app.name}</strong>}
    <small>{subtitle || app.short_reason || 'Aplicação descoberta automaticamente'}</small>
  </span>;
}

function StatusCell({ app }: { app: Application }) {
  const runtime = runtimeStatus(app);
  const http = app.http_telemetry_status ?? app.request_telemetry_status;
  return <span className={styles.statusCell}>
    <StatusBadge tone={runtime.tone}>{runtime.label}</StatusBadge>
    <small className={http === 'active' ? styles.coverageOk : styles.coverageMissing}>
      {http === 'active' ? app.requests_today === 0 ? 'Sem tráfego observado' : 'HTTP monitorado' : 'Sem telemetria HTTP'}
    </small>
  </span>;
}

export function ApplicationTable({ applications, detailsAvailable = true }: { applications: readonly Application[]; detailsAvailable?: boolean }) {
  const navigate = useNavigate();
  const columns: TableColumn<Application>[] = [
    { key: 'application', label: 'Aplicação', render: (app) => <span className={styles.applicationCell}><Server size={15} aria-hidden='true' /><ApplicationName app={app} detailsAvailable={detailsAvailable} /></span> },
    { key: 'status', label: 'Status / cobertura', render: (app) => <StatusCell app={app} /> },
    { key: 'resources', label: 'CPU / RAM', numeric: true, render: (app) => <span>{formatPercent(app.cpu_percent)}<small className={styles.subValue}>{formatBytes(app.memory_bytes)}</small></span> },
    { key: 'requests', label: 'Requisições hoje / 7d', numeric: true, render: (app) => <span>{formatNumber(app.requests_today)}<small className={styles.subValue}>{formatNumber(app.requests_7d ?? app.popularity_requests_last_7_days ?? app.requests_last_7_days)} em 7 dias</small></span> },
    { key: 'last', label: 'Último acesso', render: (app) => <time dateTime={app.last_access_at || undefined} title={app.last_access_at ? formatOptionalDate(app.last_access_at) : app.short_reason || undefined}>{formatRelativeDate(app.last_access_at)}</time> },
    { key: 'errors', label: 'Erros 5xx', numeric: true, render: (app) => formatNumber(app.errors_5xx ?? app['5xx']) },
    { key: 'restarts', label: 'Reinícios', numeric: true, render: (app) => <span className={(app.restarts ?? app.restart_count) > 0 ? styles.warning : undefined}>{formatNumber(app.restarts ?? app.restart_count)}</span> },
    { key: 'actions', label: 'Ações', render: (app) => detailsAvailable
      ? <button className={styles.details} type='button' onClick={() => navigate(`/applications/${app.id}`)}>Ver detalhes <ChevronRight size={15} aria-hidden='true' /></button>
      : <span className={styles.noDetails}><CircleHelp size={13} /> Host remoto</span> },
  ];

  return <DataTable columns={columns} rows={applications} rowKey={(app) => app.id} caption='Aplicações identificadas' rowClassName={detailsAvailable ? styles.clickableRow : undefined} onRowClick={detailsAvailable ? (app) => navigate(`/applications/${app.id}`) : undefined} />;
}
