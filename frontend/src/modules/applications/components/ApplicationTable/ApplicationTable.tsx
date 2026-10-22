import { ArrowRight, Box, Braces, CircleHelp, Route } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatMs, formatNumber, formatPercent } from '../../../../shared/utils/format';
import { formatBytes, formatOptionalDate, formatRelativeDate } from '../../helpers/application-format';
import type { Application, ApplicationStatus as AppStatus } from '../../models/application.model';
import styles from './ApplicationTable.module.css';

const stateFor = (app: Application): { label: string; tone: 'success' | 'warning' | 'danger' | 'neutral' | 'info' } => {
  const overall = app.overall_status ?? app.status;
  if (overall === 'offline') return { label: 'Offline', tone: 'danger' };
  if (overall === 'degraded') return { label: 'Degradado', tone: 'warning' };
  if (app.type === 'orphan_route') return { label: 'Não correlacionada', tone: 'warning' };
  if (app.type === 'technical_pattern' || app.type === 'static_pattern') return { label: 'Padrão técnico', tone: 'neutral' };
  if (app.runtime_status === 'not_detected') return { label: 'Sem runtime detectado', tone: 'warning' };
  if ((app.http_telemetry_status ?? app.request_telemetry_status) !== 'active') return { label: 'Sem telemetria HTTP', tone: 'warning' };
  const status = overall as AppStatus;
  const states: Partial<Record<AppStatus, { label: string; tone: 'success' | 'warning' | 'danger' | 'neutral' | 'info' }>> = {
    online: { label: 'Online', tone: 'success' }, offline: { label: 'Offline', tone: 'danger' },
    degraded: { label: 'Degradado', tone: 'warning' }, partial: { label: 'Descoberta parcial', tone: 'warning' },
    not_monitored: { label: 'Somente descoberta', tone: 'neutral' }, unavailable: { label: 'Monitoramento indisponível', tone: 'neutral' },
    unknown: { label: 'Aguardando dados', tone: 'neutral' },
  };
  return states[status] ?? { label: 'Aplicacao nao identificada', tone: 'neutral' };
};

function FriendlyName({ app, detailsAvailable }: { app: Application; detailsAvailable: boolean }) {
  const technical = app.type === 'technical_pattern' || app.type === 'static_pattern';
  const orphan = app.type === 'orphan_route';
  const label = technical ? 'Padrao tecnico' : orphan ? 'Rota nao correlacionada' : app.type === 'unknown' ? 'Aplicacao nao identificada' : app.display_name ?? app.name;
  const raw = app.raw_name ?? app.name;
  const routeHint = technical || orphan ? undefined : app.base_route ?? app.routes?.find((route) => !route.startsWith('~') && !route.startsWith('^'));
  const subtitle = [app.host ?? app.domains?.[0], routeHint, app.discovery_source ?? app.sources?.join(', ')].filter(Boolean).join(' / ');
  return <span className={styles.identity} title={technical || orphan ? raw : undefined}>
    {detailsAvailable ? <Link className={styles.nameLink} to={`/applications/${app.id}`}><strong>{label}</strong></Link> : <strong>{label}</strong>}
    <small>{subtitle || app.short_reason || (app.runtime_status === 'not_detected' ? 'Nenhum runtime associado' : 'Detalhes da descoberta')}</small>
    {!!app.sources?.length && <span className={styles.sources}>{[...new Set(app.sources)].map((source) => <span key={source}>{source.toUpperCase()}</span>)}</span>}
  </span>;
}

function StatusCell({ app }: { app: Application }) {
  const status = stateFor(app);
  const httpMissing = (app.http_telemetry_status ?? app.request_telemetry_status) !== 'active';
  const runtimeMissing = !app.runtime_status || ['not_detected', 'unavailable', 'not_monitored'].includes(app.runtime_status);
  const noTraffic = !httpMissing && app.requests_today === 0;
  return <span className={styles.statusCell}>
    <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
    {app.type === 'application' && status.label !== 'Sem runtime detectado' && runtimeMissing && <small>Sem runtime detectado</small>}
    {app.type === 'application' && status.label !== 'Sem telemetria HTTP' && httpMissing && <small>Sem telemetria HTTP</small>}
    {app.type === 'application' && noTraffic && <small>Sem tráfego hoje</small>}
  </span>;
}

export function ApplicationTable({ applications, detailsAvailable = true }: { applications: readonly Application[]; detailsAvailable?: boolean }) {
  const navigate = useNavigate();
  const columns: TableColumn<Application>[] = [
    { key: 'application', label: 'Aplicação', render: (app) => <span className={styles.applicationCell}>
      {app.type === 'orphan_route' ? <Route size={15} aria-hidden='true' /> : app.type === 'technical_pattern' || app.type === 'static_pattern' ? <Braces size={15} aria-hidden='true' /> : <Box size={15} aria-hidden='true' />}
      <FriendlyName app={app} detailsAvailable={detailsAvailable} />
    </span> },
    { key: 'status', label: 'Status', render: (app) => <StatusCell app={app} /> },
    { key: 'cpu', label: 'CPU', numeric: true, render: (app) => formatPercent(app.cpu_percent) },
    { key: 'ram', label: 'RAM', numeric: true, render: (app) => formatBytes(app.memory_bytes) },
    { key: 'requests', label: 'Req. hoje', numeric: true, render: (app) => <span title={app.short_reason || undefined}>{formatNumber(app.requests_today)}</span> },
    { key: 'popular', label: 'Req. 7 dias', numeric: true, render: (app) => formatNumber(app.requests_7d ?? app.popularity_requests_last_7_days ?? app.requests_last_7_days) },
    { key: 'p95', label: 'P95', numeric: true, render: (app) => formatMs(app.p95 ?? app.p95_ms) },
    { key: 'errors', label: 'Erros 5xx', numeric: true, render: (app) => formatNumber(app.errors_5xx ?? app['5xx']) },
    { key: 'restarts', label: 'Reinicios', numeric: true, render: (app) => <span className={(app.restarts ?? app.restart_count) > 0 ? styles.warning : undefined}>{formatNumber(app.restarts ?? app.restart_count)}</span> },
    { key: 'last', label: 'Ultimo acesso', render: (app) => <time dateTime={app.last_access_at || undefined} title={app.last_access_at ? formatOptionalDate(app.last_access_at) : app.short_reason || undefined}>{formatRelativeDate(app.last_access_at)}</time> },
    { key: 'actions', label: 'Ações', render: (app) => detailsAvailable
      ? <button className={styles.details} type='button' onClick={() => navigate(`/applications/${app.id}`)}>Ver detalhes <ArrowRight size={14} aria-hidden='true' /></button>
      : <span className={styles.noDetails}><CircleHelp size={13} /> Host remoto</span> },
  ];

  return <DataTable columns={columns} rows={applications} rowKey={(app) => app.id} caption='Aplicações descobertas no servidor' rowClassName={detailsAvailable ? styles.clickableRow : undefined} onRowClick={detailsAvailable ? (app) => navigate(`/applications/${app.id}`) : undefined} />;
}
