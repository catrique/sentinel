import { Activity, ArrowLeft, CircleHelp, Route, Server } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatMs, formatNumber, formatPercent } from '../../../../shared/utils/format';
import { ApplicationErrorsTable } from '../../components/ApplicationErrorsTable/ApplicationErrorsTable';
import { ApplicationRecentAccessTable } from '../../components/ApplicationRecentAccessTable/ApplicationRecentAccessTable';
import { EndpointTable } from '../../components/EndpointTable/EndpointTable';
import { ProcessTable } from '../../components/ProcessTable/ProcessTable';
import { DailyUsageChart } from '../../components/DailyUsageChart/DailyUsageChart';
import { formatBytes, formatDuration, formatOptionalDate } from '../../helpers/application-format';
import type { ApplicationDetail, ApplicationSection } from '../../models/application.model';
import { useApplication } from '../../hooks/use-application';
import styles from './ApplicationDetailsPage.module.css';

const sectionFor = (app: ApplicationDetail, name: string, fallback: boolean): ApplicationSection =>
  app.sections?.[name] ?? { available: fallback, reason_code: null, reason_message: null, data: null };

function sectionRows<T>(section: ApplicationSection, key?: string): T[] {
  const data = section.data;
  const rows = key && data && typeof data === 'object' && !Array.isArray(data)
    ? (data as Record<string, unknown>)[key]
    : data;
  return Array.isArray(rows) ? rows as T[] : [];
}

function statusFor(app: ApplicationDetail) {
  const state = app.overall_status ?? app.status;
  if (state === 'offline' || app.processes.some((process) => process.status === 'offline')) return { label: 'Offline', tone: 'danger' as const };
  if (state === 'degraded' || app.processes.some((process) => process.status === 'errored')) return { label: 'Degradado', tone: 'warning' as const };
  if (state === 'online' || app.processes.some((process) => process.status === 'online')
    || app.http.coverage.events_loaded > 0) return { label: 'Online', tone: 'success' as const };
  return { label: 'Não verificável', tone: 'neutral' as const };
}
export function ApplicationDetailsPage() {
  const { applicationId } = useParams();
  const { application: app, error } = useApplication(applicationId);
  if (!app) return <PageContainer title={error ? 'Aplicação não encontrada' : 'Carregando aplicação'} description='Detalhes de descoberta e monitoramento.'>
    {error ? <EmptyState title='Não foi possível abrir a aplicação' description={error} action={<Link to='/applications'>Voltar para aplicações</Link>} /> : <LoadingState message='Consultando aplicação…' />}
  </PageContainer>;

  const runtimeSection = sectionFor(app, 'runtime', !!app.processes.length);
  const latencySection = sectionFor(app, 'latency', app.p95_ms !== null || app.average_ms !== null);
  const errorsSection = sectionFor(app, 'errors', app.top_errors.length > 0 || app.http.status === 'active');
  const endpointsSection = sectionFor(app, 'endpoints', app.endpoints.length > 0 || app.http.status === 'active');
  const recentSection = sectionFor(app, 'recent_accesses', app.recent_accesses.length > 0 || app.http.status === 'active');
  const errors = app.top_errors.length ? app.top_errors : sectionRows<typeof app.top_errors[number]>(errorsSection, 'items');
  const endpoints = app.endpoints.length ? app.endpoints : sectionRows<typeof app.endpoints[number]>(endpointsSection);
  const recentAccesses = app.recent_accesses.length ? app.recent_accesses : sectionRows<typeof app.recent_accesses[number]>(recentSection);
  const hasHttp = app.http_telemetry_status === 'active' || app.request_telemetry_status === 'active';
  const identity = app.type === 'orphan_route' ? 'Rota nao correlacionada' : app.type === 'static_pattern' || app.type === 'technical_pattern' ? 'Padrao tecnico' : app.display_name ?? app.name;
  const status = statusFor(app);
  const sourceNames = (app.discovery_source ?? app.sources?.join('+') ?? '').split(/[+,]/).filter(Boolean);
  const runtimeLabel = app.process_manager ? app.process_manager.toUpperCase() : app.runtime_status === 'not_detected' ? 'Não detectado' : 'Indisponível';
  const httpLabel = hasHttp ? app.http.coverage.events_loaded ? 'Ativa' : 'Ativa · sem eventos'
    : app.http.status === 'disabled' ? 'Coleta desativada' : 'Indisponível';

  return <PageContainer title={identity} description='Estado, descoberta e cobertura de monitoramento.'>
    <nav className={styles.breadcrumb} aria-label='Navegação estrutural'><Link to='/applications'><ArrowLeft size={14} />Voltar para aplicações</Link><span>/</span><span>{identity}</span></nav>
    <Panel title='Cobertura e processos' description='Status, rota, runtime e processos associados.' action={sourceNames.length > 0 ? <div className={styles.sourceBadges} aria-label='Fontes de descoberta'>{sourceNames.map((source) => <StatusBadge key={source} tone='info' dot={false}>{source.toUpperCase()}</StatusBadge>)}</div> : undefined}>
      <section className={styles.summary} aria-label='Cobertura da aplicação'>
        <div className={styles.summaryGrid}>
          <div><CircleHelp size={15} /><span>Status</span><strong>{status.label}</strong></div>
          <div><Route size={15} /><span>Rota base</span><strong>{app.base_route ?? app.routes?.find((route) => !route.startsWith('~') && !route.startsWith('^')) ?? 'Não identificada'}</strong></div>
          <div><Server size={15} /><span>Runtime</span><strong>{runtimeLabel}</strong></div>
          <div><Activity size={15} /><span>Telemetria HTTP</span><strong>{httpLabel}</strong></div>
        </div>
        {(app.type === 'technical_pattern' || app.type === 'static_pattern' || app.type === 'orphan_route') && <details className={styles.raw}><summary>Ver sinal bruto da descoberta</summary><code>{app.raw_name ?? app.name}</code></details>}
        {app.processes.length > 0 ? <div className={styles.processSection}>
          <div className={styles.processHeader}><h3>Processos associados</h3><span>{app.processes.length.toLocaleString('pt-BR')} {app.processes.length === 1 ? 'processo' : 'processos'}</span></div>
          <ProcessTable processes={app.processes} />
          <p className={styles.coverage}>Último início: {formatOptionalDate(app.last_start_at)}{app.last_publication_at ? ` · Última publicação estimada: ${formatOptionalDate(app.last_publication_at)}` : ''}</p>
        </div> : <p className={styles.noProcesses}>Nenhum processo associado.</p>}
      </section>
    </Panel>
    {(app.cpu_percent !== null || app.memory_bytes !== null || app.uptime_seconds !== null || app.restart_count > 0) && <MetricGrid metrics={[
      ...(app.cpu_percent !== null ? [{ label: 'CPU', value: formatPercent(app.cpu_percent), description: 'Consumo agregado dos processos observados.' }] : []),
      ...(app.memory_bytes !== null ? [{ label: 'RAM', value: formatBytes(app.memory_bytes), description: 'Memória residente agregada.' }] : []),
      ...(app.uptime_seconds !== null ? [{ label: 'Uptime', value: formatDuration(app.uptime_seconds), description: 'Menor uptime entre processos online.' }] : []),
      ...((app.restarts ?? app.restart_count) > 0 ? [{ label: 'Reinícios', value: formatNumber(app.restarts ?? app.restart_count), description: 'Reinícios reportados pelo runtime.' }] : []),
    ]} />}

    {(app.daily_requests?.length || app.utilization_periods) && <Panel title='Utilização observada' description='Alcance estimado, requisições relevantes e dias ativos em São Paulo.'>
      {app.utilization_periods && <div className={styles.usagePeriods}>{([1, 7, 30] as const).map((days) => {
        const period = app.utilization_periods?.[String(days)];
        if (!period) return null;
        const excluded = period.raw_requests ? Math.round(period.technical_excluded / period.raw_requests * 100) : 0;
        return <div key={days}><strong>{days === 1 ? 'Hoje' : `${days} dias`}</strong><span>{period.reach_estimate?.toLocaleString('pt-BR') ?? '—'} endereços est.</span><span>{period.requests.toLocaleString('pt-BR')} requisições · {period.active_days} dias ativos</span><small>{excluded}% tráfego técnico excluído · cobertura observada {Math.round(period.coverage.coverage_ratio * 100)}%</small></div>;
      })}</div>}
      {app.daily_requests?.length ? <DailyUsageChart points={app.daily_requests} /> : null}
      {app.daily_requests?.some((day) => day.coverage_state !== 'none') ? <div className={styles.usageTable}><table><thead><tr><th>Dia</th><th>Alcance estimado</th><th>Requisi&#231;&#245;es</th><th>Exclu&#237;das</th></tr></thead><tbody>{app.daily_requests.filter((day) => day.coverage_state !== 'none').slice().reverse().map((day) => <tr key={day.day}><td>{day.day}</td><td>{day.reach_estimate?.toLocaleString('pt-BR') ?? '—'}</td><td>{day.popularity_requests?.toLocaleString('pt-BR') ?? '—'}</td><td>{day.technical_excluded?.toLocaleString('pt-BR') ?? '—'}</td></tr>)}</tbody></table></div> : null}
      <p className={styles.coverage}>Fonte: log Nginx, campo $remote_addr. Alcance é estimativa de endereços, não de pessoas. Proxies, NAT e múltiplos dispositivos podem distorcer a estimativa; períodos sem esboço íntegro exibem —.</p>
    </Panel>}

    {hasHttp && <Panel title='Telemetria HTTP' description='Métricas da janela de log disponível.'>
      <MetricGrid metrics={[
        { label: 'Requisições hoje', value: formatNumber(app.http.requests_today), description: 'Desde 00:00 em São Paulo nos agregados.' },
        { label: 'Últimos 30 dias', value: formatNumber(app.requests_30d), description: 'Soma dos dias observados; confira a cobertura.' },
        { label: 'Última hora', value: formatNumber(app.http.requests_last_hour), description: 'Janela móvel de 60 minutos.' },
        { label: 'IPs na janela recente', value: formatNumber(app.http.unique_ips_today), description: 'Endereços observados em memória; não identifica pessoas.' },
        { label: 'Erros 5xx', value: formatNumber(app.http.errors['5xx']), description: 'Respostas HTTP de servidor.' },
        { label: 'Taxa de erro', value: formatPercent(app.http.errors.error_rate_percent), description: `${formatNumber(app.http.errors['4xx'])} respostas 4xx.` },
      ]} />
      <p className={styles.coverage}>{app.http.coverage.coverage_from && app.http.coverage.coverage_to ? `${app.http.coverage.partial ? 'Cobertura parcial' : 'Cobertura'}: ${formatOptionalDate(app.http.coverage.coverage_from)} – ${formatOptionalDate(app.http.coverage.coverage_to)} · ${formatNumber(app.http.coverage.events_loaded)} eventos.` : 'Coleta ativa; sem eventos na janela disponível.'}</p>
    </Panel>}


    {latencySection.available && [app.latency.average_ms, app.latency.p90_ms, app.latency.p95_ms, app.latency.p99_ms].some((value) => value !== null) && <Panel title='Latência' description='Distribuição observada nas requisições HTTP.'><MetricGrid metrics={[
      ...([['Média', app.latency.average_ms], ['P90', app.latency.p90_ms], ['P95', app.latency.p95_ms], ['P99', app.latency.p99_ms]] as const).filter((entry) => entry[1] !== null).map(([label, value]) => ({ label, value: formatMs(value), description: 'Latência observada.' })),
    ]} /></Panel>}
    <Panel title='Erros HTTP' description='Erros observados na janela disponível.'>{errors.length ? <ApplicationErrorsTable errors={errors} /> : <p className={styles.tableEmpty}>{errorsSection.available ? 'Nenhum erro HTTP observado.' : errorsSection.reason_message ?? 'Telemetria HTTP indisponível.'}</p>}</Panel>
    <Panel title='Endpoints' description='Volume, latência e erros por endpoint.'>{endpoints.length ? <EndpointTable endpoints={endpoints} /> : <p className={styles.tableEmpty}>{endpointsSection.available ? 'Nenhum endpoint observado.' : endpointsSection.reason_message ?? 'Telemetria HTTP indisponível.'}</p>}</Panel>
    <Panel title='Acessos recentes' description='Até 20 acessos correlacionados.'>{recentAccesses.length ? <ApplicationRecentAccessTable accesses={recentAccesses} /> : <p className={styles.tableEmpty}>{recentSection.available ? 'Nenhum acesso recente.' : recentSection.reason_message ?? 'Telemetria HTTP indisponível.'}</p>}</Panel>
    {hasHttp && app.http.coverage.events_loaded === 0 && <p className={styles.noEvents}><CircleHelp size={15} /> Telemetria ativa, sem requisições observadas na janela disponível.</p>}
    {!hasHttp && !runtimeSection.available && <EmptyState title='Monitoramento ainda não disponível' description='A aplicação foi descoberta, mas não há runtime nem telemetria HTTP para exibir.' />}
  </PageContainer>;
}
