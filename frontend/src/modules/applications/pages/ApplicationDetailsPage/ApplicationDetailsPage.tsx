import { Activity, AlertTriangle, ArrowLeft, CircleHelp, Globe2, Route, Server } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { formatMs, formatNumber, formatPercent } from '../../../../shared/utils/format';
import { ApplicationErrorsTable } from '../../components/ApplicationErrorsTable/ApplicationErrorsTable';
import { ApplicationRecentAccessTable } from '../../components/ApplicationRecentAccessTable/ApplicationRecentAccessTable';
import { EndpointTable } from '../../components/EndpointTable/EndpointTable';
import { ProcessTable } from '../../components/ProcessTable/ProcessTable';
import { formatBytes, formatDuration, formatOptionalDate } from '../../helpers/application-format';
import type { ApplicationDetail, ApplicationSection } from '../../models/application.model';
import { useApplication } from '../../hooks/use-application';
import styles from './ApplicationDetailsPage.module.css';

const sectionFor = (app: ApplicationDetail, name: string, fallback: boolean): ApplicationSection =>
  app.sections?.[name] ?? { available: fallback, reason_code: null, reason_message: null, data: null };

function statusFor(app: ApplicationDetail) {
  if (app.type === 'orphan_route') return { label: 'Não correlacionada', tone: 'warning' as const };
  const state = app.overall_status ?? app.status;
  if (state === 'offline') return { label: 'Offline', tone: 'danger' as const };
  if (state === 'degraded') return { label: 'Degradado', tone: 'warning' as const };
  if (app.runtime_status === 'not_detected') return { label: 'Sem runtime detectado', tone: 'warning' as const };
  if ((app.http_telemetry_status ?? app.request_telemetry_status) !== 'active') return { label: 'Sem telemetria HTTP', tone: 'warning' as const };
  const labels = {
    online: ['Online', 'success'], offline: ['Offline', 'danger'], degraded: ['Degradado', 'warning'],
    partial: ['Descoberta parcial', 'warning'], not_monitored: ['Somente descoberta', 'neutral'],
    unavailable: ['Monitoramento indisponível', 'neutral'], unknown: ['Aguardando dados', 'neutral'],
  } as const;
  const [label, tone] = labels[state] ?? labels.unknown;
  return { label, tone };
}

function CoverageWarning({ title, section, reason }: { title: string; section: ApplicationSection; reason?: string }) {
  const message = section.reason_message ?? reason ?? 'A fonte necessaria nao forneceu dados para esta aplicacao.';
  const tips: Record<string, string> = {
    nginx_permission_denied: 'Conceda ao usuário do Sentinel permissão de leitura somente nos arquivos de access log.',
    nginx_log_unavailable: 'Confira se o Nginx grava logs estruturados no formato esperado e se o caminho está acessível.',
    nginx_disabled: 'Ative a coleta Nginx na configuração do Sentinel.',
    nginx_not_configured: 'Configure um access log compatível ou habilite a descoberta automática do Nginx.',
    no_runtime_detected: 'Confira se PM2, Docker ou systemd está disponível para o usuário do Sentinel.',
    correlation_failed: 'Associe manualmente rota e runtime quando não houver porta, domínio ou caminho comum.',
  };
  return <aside className={styles.warning} role='status'>
    <AlertTriangle size={17} aria-hidden='true' />
    <div><strong>{title}</strong><p>{message}</p>{tips[section.reason_code || ''] && <small>{tips[section.reason_code || '']}</small>}</div>
  </aside>;
}

export function ApplicationDetailsPage() {
  const { applicationId } = useParams();
  const { application: app, error } = useApplication(applicationId);
  if (!app) return <PageContainer title={error ? 'Aplicação não encontrada' : 'Carregando aplicação'} description='Detalhes de descoberta e monitoramento.'>
    {error ? <EmptyState title='Não foi possível abrir a aplicação' description={error} action={<Link to='/applications'>Voltar para aplicações</Link>} /> : <LoadingState message='Consultando aplicação…' />}
  </PageContainer>;

  const httpSection = sectionFor(app, 'http_telemetry', app.request_telemetry_status === 'active');
  const runtimeSection = sectionFor(app, 'runtime', !!app.processes.length);
  const latencySection = sectionFor(app, 'latency', app.p95_ms !== null || app.average_ms !== null);
  const errorsSection = sectionFor(app, 'errors', app.top_errors.length > 0 || app.http.status === 'active');
  const availabilitySection = sectionFor(app, 'availability', !!app.availability_events?.length);
  const hasHttp = app.http_telemetry_status === 'active' || app.request_telemetry_status === 'active';
  const identity = app.type === 'orphan_route' ? 'Rota nao correlacionada' : app.type === 'static_pattern' || app.type === 'technical_pattern' ? 'Padrao tecnico' : app.display_name ?? app.name;
  const status = statusFor(app);
  const httpReason = app.reasons?.find((item) => item.code.startsWith('nginx_') || item.code === 'telemetry_storage_error')?.message;
  const runtimeReason = app.reasons?.find((item) => item.code === 'no_runtime_detected' || item.code.endsWith('_unavailable') || item.code === 'runtime_offline')?.message;
  const sourceNames = (app.discovery_source ?? app.sources?.join('+') ?? '').split(/[+,]/).filter(Boolean);
  const runtimeLabel = app.process_manager ? `${app.process_manager.toUpperCase()} · ${app.processes.map((process) => process.name).join(', ')}` : app.runtime_status === 'not_detected' ? 'Não detectado' : 'Indisponível';
  const httpLabel = hasHttp ? app.http.coverage.events_loaded ? 'Ativa' : 'Ativa · sem eventos' : app.http.status === 'disabled' ? 'Coleta desativada' : 'Indisponível';

  return <PageContainer title={identity} description='Estado, descoberta e cobertura de monitoramento.' action={<StatusBadge tone={status.tone}>{status.label}</StatusBadge>}>
    <nav className={styles.breadcrumb} aria-label='Navegação estrutural'><Link to='/applications'><ArrowLeft size={14} />Voltar para aplicações</Link><span>/</span><span>{identity}</span></nav>
    <section className={styles.summary} aria-label='Resumo da aplicação'>
      <div className={styles.summaryTop}><div><span className={styles.eyebrow}>COBERTURA</span><strong>{app.monitoring_coverage?.state === 'full' ? 'Totalmente monitorada' : app.monitoring_coverage?.state === 'not_monitored' ? 'Somente descoberta' : app.type === 'orphan_route' ? 'Não correlacionada' : 'Parcialmente monitorada'}</strong></div>
        <div className={styles.sourceBadges}>{sourceNames.map((source) => <StatusBadge key={source} tone='info' dot={false}>{source.toUpperCase()}</StatusBadge>)}</div>
      </div>
      <div className={styles.summaryGrid}>
        <div><Globe2 size={15} /><span>Dominio</span><strong>{app.host ?? app.domains?.join(', ') ?? 'Nao identificado'}</strong></div>
        <div><Route size={15} /><span>Rota base</span><strong>{app.base_route ?? app.routes?.find((route) => !route.startsWith('~') && !route.startsWith('^')) ?? 'Nao identificada'}</strong></div>
        <div><Server size={15} /><span>Runtime</span><strong>{runtimeLabel}</strong></div>
        <div><Activity size={15} /><span>Telemetria HTTP</span><strong>{httpLabel}</strong></div>
      </div>
      {(app.type === 'technical_pattern' || app.type === 'static_pattern' || app.type === 'orphan_route') && <details className={styles.raw}><summary>Ver sinal bruto da descoberta</summary><code>{app.raw_name ?? app.name}</code></details>}
    </section>

    {!httpSection.available && <CoverageWarning title={app.http.status === 'disabled' ? 'Coleta HTTP desativada' : 'Telemetria HTTP indisponível'} section={httpSection} reason={httpReason} />}
    {!runtimeSection.available && <CoverageWarning title={app.runtime_status === 'not_detected' ? 'Runtime não detectado' : 'Runtime indisponível'} section={runtimeSection} reason={runtimeReason} />}
    {app.correlation_state && !['fully_correlated', 'full'].includes(app.correlation_state) && app.type !== 'orphan_route' && <CoverageWarning title='Aplicação descoberta parcialmente' section={sectionFor(app, 'summary', false)} reason={app.reasons?.find((item) => item.code.includes('correlation'))?.message} />}

    {(app.cpu_percent !== null || app.memory_bytes !== null || app.uptime_seconds !== null || app.restart_count > 0) && <MetricGrid metrics={[
      ...(app.cpu_percent !== null ? [{ label: 'CPU', value: formatPercent(app.cpu_percent), description: 'Consumo agregado dos processos observados.' }] : []),
      ...(app.memory_bytes !== null ? [{ label: 'RAM', value: formatBytes(app.memory_bytes), description: 'Memória residente agregada.' }] : []),
      ...(app.uptime_seconds !== null ? [{ label: 'Uptime', value: formatDuration(app.uptime_seconds), description: 'Menor uptime entre processos online.' }] : []),
      ...((app.restarts ?? app.restart_count) > 0 ? [{ label: 'Reinicios', value: formatNumber(app.restarts ?? app.restart_count), description: 'Reinicios reportados pelo runtime.' }] : []),
    ]} />}

    {(app.daily_requests?.length || app.utilization_periods) && <Panel title='Utilização observada' description='Alcance estimado, requisições relevantes e dias ativos em São Paulo.'>
      {app.utilization_periods && <div className={styles.usagePeriods}>{([1, 7, 30] as const).map((days) => {
        const period = app.utilization_periods?.[String(days)];
        if (!period) return null;
        const excluded = period.raw_requests ? Math.round(period.technical_excluded / period.raw_requests * 100) : 0;
        return <div key={days}><strong>{days === 1 ? 'Hoje' : `${days} dias`}</strong><span>{period.reach_estimate?.toLocaleString('pt-BR') ?? '—'} endereços est.</span><span>{period.requests.toLocaleString('pt-BR')} requisições · {period.active_days} dias ativos</span><small>{excluded}% tráfego técnico excluído · cobertura observada {Math.round(period.coverage.coverage_ratio * 100)}%</small></div>;
      })}</div>}
      {app.daily_requests?.some((item) => item.popularity_requests > 0) && <TimeSeriesChart points={app.daily_requests.map((item) => ({ label: item.day, value: item.popularity_requests }))} label='Requisições relevantes' unit='requests' />}
      {app.daily_requests?.length ? <div className={styles.usageTable}><table><thead><tr><th>Dia</th><th>Alcance est.</th><th>Requisições</th><th>Excluídas</th></tr></thead><tbody>{app.daily_requests.map((day) => <tr key={day.day}><td>{day.day}</td><td>{day.reach_estimate?.toLocaleString('pt-BR') ?? '—'}</td><td>{day.popularity_requests.toLocaleString('pt-BR')}</td><td>{day.technical_excluded?.toLocaleString('pt-BR') ?? '—'}</td></tr>)}</tbody></table></div> : null}
      <p className={styles.coverage}>Fonte: log Nginx, campo $remote_addr. Alcance é estimativa de endereços, não de pessoas. Proxies, NAT e múltiplos dispositivos podem distorcer a estimativa; períodos sem esboço íntegro exibem —.</p>
    </Panel>}
    {availabilitySection.available && app.availability_events?.length ? <Panel title='Disponibilidade' description='Transições registradas pelo Sentinel.'><ol className={styles.events}>{app.availability_events.slice(-8).reverse().map((event, index) => <li key={`${event.observed_at}-${index}`}><strong>{event.status}</strong><time dateTime={event.observed_at}>{formatOptionalDate(event.observed_at)}</time></li>)}</ol></Panel> : null}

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

    {runtimeSection.available && app.processes.length > 0 && <Panel title='Runtime e processos' description='Processos associados à aplicação.'><ProcessTable processes={app.processes} /><p className={styles.coverage}>Último início: {formatOptionalDate(app.last_start_at)}{app.last_publication_at ? ` · Última publicação estimada: ${formatOptionalDate(app.last_publication_at)}` : ''}</p></Panel>}

    {latencySection.available && [app.latency.average_ms, app.latency.p90_ms, app.latency.p95_ms, app.latency.p99_ms].some((value) => value !== null) && <Panel title='Latência' description='Distribuição observada nas requisições HTTP.'><MetricGrid metrics={[
      ...([['Média', app.latency.average_ms], ['P90', app.latency.p90_ms], ['P95', app.latency.p95_ms], ['P99', app.latency.p99_ms]] as const).filter((entry) => entry[1] !== null).map(([label, value]) => ({ label, value: formatMs(value), description: 'Latência observada.' })),
    ]} /></Panel>}
    {errorsSection.available && app.top_errors.length > 0 && <Panel title='Erros HTTP' description='Erros observados na janela disponível.'><ApplicationErrorsTable errors={app.top_errors} /></Panel>}
    {app.endpoints.length > 0 && <Panel title='Endpoints' description='Volume, latência e erros por endpoint.'><EndpointTable endpoints={app.endpoints} /></Panel>}
    {app.recent_accesses.length > 0 && <Panel title='Acessos recentes' description='Até 20 acessos correlacionados.'><ApplicationRecentAccessTable accesses={app.recent_accesses} /></Panel>}
    {hasHttp && app.http.coverage.events_loaded === 0 && <p className={styles.noEvents}><CircleHelp size={15} /> Telemetria ativa, sem requisições observadas na janela disponível.</p>}
    {!hasHttp && !runtimeSection.available && <EmptyState title='Monitoramento ainda não disponível' description='A aplicação foi descoberta, mas não há runtime nem telemetria HTTP para exibir.' />}
  </PageContainer>;
}
