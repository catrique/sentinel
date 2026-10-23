import { useEffect, useState } from 'react';
import { catchError, exhaustMap, map, of, timer } from 'rxjs';
import { Link } from 'react-router-dom';
import { useHostContext } from '../../../../core/hosts/HostContext';
import { useCollectorDiagnostics } from '../../../../core/hosts/use-collector-diagnostics';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { formatBytes } from '../../../../shared/formatters/format-bytes';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import { formatUptime } from '../../../database/helpers/database-format';
import { useApplications } from '../../../applications/hooks/use-applications';
import { useDatabasePageData } from '../../../database/hooks/use-database-page-data';
import { useServerOverview } from '../../../server/hooks/use-server-overview';
import { queriesHandler } from '../../../../shared/networking/queries/queries-handler.service';
import styles from './DashboardPage.module.css';

type TrafficCoverage = { period_start_local: string; first_observed_hour: string | null; last_access_at: string | null; partial: boolean };
type UsageEntry = { application_id: string; display_name: string; usage_kind: 'web' | 'api'; reach_estimate: number | null; requests: number; technical_excluded: number; active_days: number };
type UsageRanking = { sort_by: 'reach' | 'requests' | 'days'; reach_fallback: boolean; most_used: UsageEntry[]; least_used: UsageEntry[]; no_use_observed: UsageEntry[]; insufficient_data: UsageEntry[]; usage_kinds: Record<string, number> };
type UsageCoverage = { window_minutes: number; observed_minutes: number; coverage_ratio: number; first_observed_at: string | null; last_collection_at: string | null; sufficient: boolean };

type ManagementHistory = {
  requests: { day: string; requests: number; raw_requests: number; errors_5xx: number }[];
  requests_state: string;
  requests_coverage: TrafficCoverage;
  requests_coverage_by_period: Record<'today' | '7d' | '30d', TrafficCoverage>;
  incidents: { application_id: string; started_at: string; recovered_at: string | null; duration_seconds: number | null }[];
  application_ranking: { application_id: string; display_name: string; requests: number; errors_5xx: number }[];
  least_used_applications: { application_id: string; display_name: string; requests: number; errors_5xx: number }[];
  utilization_period_days?: 0 | 1 | 7 | 30;
  utilization_requested_period_days?: 0 | 1 | 7 | 30;
  utilization_coverage?: UsageCoverage;
  utilization_ranking?: UsageRanking;
  host_history: Record<string, { period_start: string; average: number; maximum: number }[]>;
  retention_days: number;
};

const labels: Record<string, string> = {
  host: 'Host', processes: 'Processos', nginx_config: 'Configuração Nginx',
  nginx_log: 'Logs Nginx', mysql_summary: 'Resumo MySQL', mysql_ranking: 'Ranking SQL',
};

export function DashboardPage() {
  const [mode, setMode] = useState<'managerial' | 'technical'>('managerial');
  const [usageDays, setUsageDays] = useState<0 | 1 | 7 | 30>(30);
  const [usageSort, setUsageSort] = useState<'reach' | 'requests' | 'days'>('reach');
  const [history, setHistory] = useState<ManagementHistory | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const { selected, snapshot, error: remoteError } = useHostContext();
  const remote = selected?.mode === 'agent';
  useEffect(() => {
    if (remote) { setHistory(null); setHistoryError(null); return; }
    const subscription = timer(0, 60_000).pipe(exhaustMap(() => queriesHandler.http
      .get<ManagementHistory>(`/overview/history?period_days=${usageDays}&sort_by=${usageSort}`)
      .pipe(map((data) => ({ data })), catchError((error: unknown) => of({ error }))))).subscribe((event) => {
        if ('data' in event) { setHistory(event.data); setHistoryError(null); }
        else setHistoryError(event.error instanceof Error ? event.error.message : 'Histórico indisponível.');
      });
    return () => subscription.unsubscribe();
  }, [remote, usageDays, usageSort]);
  const { overview, error: hostError } = useServerOverview();
  const { applications, error: appsError } = useApplications();
  const { overview: mysqlResource } = useDatabasePageData();
  const { data: diagnostics, error: diagnosticsError } = useCollectorDiagnostics();
  const appItems = (remote ? (snapshot?.applications ?? []) : (applications ?? [])).filter((app) => app.type === 'application');
  const businessItems = appItems.filter((app) => app.usage_kind === 'web' || app.usage_kind === 'api');
  const online = appItems.filter((app) => app.runtime_status === 'online').length;
  const offline = appItems.filter((app) => app.runtime_status === 'offline' || app.runtime_status === 'degraded').length;
  const requestTotal = businessItems.reduce<number | null>((total, app) => {
    const count = app.requests_today;
    return total === null || count === null || count === undefined ? null : total + count;
  }, businessItems.length ? 0 : null);
  const mysql = remote ? snapshot?.mysql : mysqlResource.data;
  const mysqlStatus = mysql?.status ?? 'unavailable';
  const cpu = remote ? snapshot?.system.cpu_percent : overview?.cpu.percent;
  const memory = remote ? snapshot?.system.memory_percent : overview?.memory.percent;
  const hasHttpHistory = !remote && Boolean(history?.requests.length);
  const monthlyObserved = !remote && history && (history.requests.length > 0 ||
    (history.requests_state === 'empty' && history.utilization_period_days === 30 &&
      history.utilization_coverage?.sufficient))
    ? history.requests.reduce((sum, day) => sum + day.requests, 0) : null;
  const usage = history?.utilization_ranking;
  const usageCoverage = history?.utilization_coverage;
  const usageValue = (item: UsageEntry) => usage?.sort_by === 'reach' ? item.reach_estimate ?? 0 : usage?.sort_by === 'days' ? item.active_days : item.requests;
  const maxUsage = Math.max(1, ...(usage?.most_used ?? []).map(usageValue));

  return (
    <PageContainer title='Visão Geral' description={`Saúde e atividade${selected ? ` de ${selected.hostname}` : ' do host monitorado'}.`}>
      <div className={styles.modes} role='tablist' aria-label='Visão do Sentinel'>
        <button type='button' role='tab' aria-selected={mode === 'managerial'} className={mode === 'managerial' ? styles.activeMode : ''} onClick={() => setMode('managerial')}>Visão Gerencial</button>
        <button type='button' role='tab' aria-selected={mode === 'technical'} className={mode === 'technical' ? styles.activeMode : ''} onClick={() => setMode('technical')}>Visão Técnica</button>
      </div>
      {(hostError || appsError || diagnosticsError || remoteError) && <p className={styles.error}>{hostError ?? appsError ?? diagnosticsError ?? remoteError}</p>}
      {remote && <p className={styles.notice}>Host remoto: snapshot resumido. Métricas detalhadas disponíveis apenas para o host local.</p>}
      {!remote && !overview && !hostError ? <LoadingState message='Aguardando métricas do host…' /> : remote && !snapshot ? (remoteError ? <EmptyState title='Snapshot remoto indisponível' description={remoteError} /> : <LoadingState message='Aguardando snapshot do agente…' />) : <>
        {mode === 'managerial' && <>
          <MetricGrid metrics={[
            { label: 'Tráfego bruto hoje', value: requestTotal?.toLocaleString('pt-BR') ?? '—', description: requestTotal === null ? 'Telemetria HTTP indisponível' : 'Requisições observadas nas aplicações' },
            { label: 'Requisições relevantes em 30 dias', value: monthlyObserved?.toLocaleString('pt-BR') ?? '—', description: remote ? 'Histórico remoto ainda não coletado pela Central' : history?.requests_coverage?.first_observed_hour ? `Todos os serviços · desde ${formatDateTime(history.requests_coverage.first_observed_hour)} · cobertura parcial` : monthlyObserved === 0 ? 'Cobertura verificada; sem tráfego observado' : historyError ?? 'Cobertura insuficiente para afirmar zero acesso' },
            { label: 'Incidentes em 30 dias', value: history?.incidents.length.toLocaleString('pt-BR') ?? '—', description: 'Quedas confirmadas por coleta contínua' },
            { label: 'Aplicações de negócio ativas', value: `${businessItems.filter((app) => app.runtime_status === 'online').length}`, description: `${businessItems.filter((app) => app.runtime_status === 'offline' || app.runtime_status === 'degraded').length} offline ou degradadas · Sentinel excluído` },
          ]} />
          {historyError && <p className={styles.error}>{historyError}</p>}
          {hasHttpHistory && history?.requests_state !== 'available' && <p className={styles.notice}>Histórico observado preservado. Fonte HTTP atual: {history?.requests_state ?? 'indisponível'}; a cobertura do período pode estar incompleta.</p>}
          {!hasHttpHistory && !usage?.most_used.length && <p className={styles.notice}>{monthlyObserved === 0 ? 'Nenhuma requisição relevante observada no período.' : 'Telemetria HTTP sem dados válidos.'} Estado da fonte: {remote ? 'histórico remoto indisponível' : diagnostics?.collectors.nginx_log?.state ?? history?.requests_state ?? 'aguardando diagnóstico'}. Consulte a Visão Técnica para investigar a coleta.</p>}
          {hasHttpHistory && <Panel title='Tendência de utilização' description='Requisições relevantes observadas por dia em São Paulo · cobertura parcial'>
            {remote ? <EmptyState title='Histórico remoto indisponível' description='Agente ainda envia apenas snapshot atual; Central não persiste histórico remoto.' /> : history?.requests.length ? <div className={styles.trend}>{history.requests.slice(-14).map((day) => {
              const max = Math.max(1, ...history.requests.map((item) => item.requests));
              return <div className={styles.trendDay} key={day.day} title={`${day.day}: ${day.requests} requisições relevantes observadas`}><div className={styles.bar} style={{ height: `${Math.max(3, day.requests / max * 100)}%` }} /><span>{day.day.slice(8)}</span></div>;
            })}</div> : <EmptyState title='Histórico ainda não disponível' description='Os agregados aparecem após as primeiras coletas.' />}
          </Panel>}
          <Panel title='Utilização das aplicações' description='Alcance estimado, requisições relevantes e dias com atividade.'>
            <div className={styles.usageControls}>
              <label>Período<select value={usageDays} onChange={(event) => setUsageDays(Number(event.target.value) as 0 | 1 | 7 | 30)}><option value={0}>Desde o início da coleta</option><option value={1}>Hoje</option><option value={7}>7 dias</option><option value={30}>30 dias</option></select></label>
              <label>Ordenar<select value={usageSort} onChange={(event) => setUsageSort(event.target.value as 'reach' | 'requests' | 'days')}><option value='reach'>Alcance</option><option value='requests'>Requisições</option><option value='days'>Dias ativos</option></select></label>
            </div>
            <p className={styles.usageNote}>{history?.utilization_period_days === 0 && usageDays !== 0 ? 'Dados parciais: período solicitado ainda sem cobertura suficiente; exibindo desde o início da coleta. ' : usageCoverage?.sufficient ? 'Cobertura suficiente para a janela selecionada. ' : 'Dados parciais. '}{usageCoverage?.first_observed_at ? `Monitoramento iniciado em ${formatDateTime(usageCoverage.first_observed_at)}.` : 'Aguardando a primeira coleta.'} {usageCoverage?.last_collection_at ? `Última coleta: ${formatDateTime(usageCoverage.last_collection_at)}.` : ''} {usageCoverage ? `Cobertura da janela: ${Math.round(usageCoverage.coverage_ratio * 100)}% (${Math.round(usageCoverage.observed_minutes / 60)} de ${Math.round(usageCoverage.window_minutes / 60)} h observadas).` : ''} Os indicadores ficarão mais completos conforme novos dados forem coletados. {usage?.reach_fallback ? 'Alcance estimado indisponível por falta de endereços válidos; ordenação por requisições.' : ''} Endereços distintos são estimativas, não usuários identificados.</p>
            {usage?.most_used.length ? <div className={styles.usageRanking}>{usage.most_used.map((item, index) => <Link to={`/applications/${item.application_id}`} key={item.application_id}><span className={styles.usageName}><b>{index + 1}.</b> {item.display_name}<small>{item.usage_kind === 'api' ? 'API' : 'Web'}</small></span><span className={styles.usageBar}><i style={{ width: `${Math.max(2, usageValue(item) / maxUsage * 100)}%` }} /></span><span className={styles.usageMetrics}><strong>{item.reach_estimate?.toLocaleString('pt-BR') ?? '—'} alcance est.</strong><small>{item.requests.toLocaleString('pt-BR')} req. · {item.active_days} dias</small></span></Link>)}</div> : <EmptyState title='Coletando dados de utilização' description='Assim que os primeiros eventos forem observados, o ranking parcial aparecerá aqui.' />}
            {usage?.least_used.length ? <details className={styles.usageGroup}><summary>Menor utilização observada ({usage.least_used.length})</summary>{usage.least_used.map((item) => <Link to={`/applications/${item.application_id}`} key={item.application_id}>{item.display_name}<span>{item.reach_estimate?.toLocaleString('pt-BR') ?? '—'} alcance · {item.requests.toLocaleString('pt-BR')} req. · {item.active_days} d</span></Link>)}</details> : null}
            {usage?.no_use_observed.length ? <details className={styles.usageGroup}><summary>Sem uso observado ({usage.no_use_observed.length})</summary>{usage.no_use_observed.map((item) => <Link to={`/applications/${item.application_id}`} key={item.application_id}>{item.display_name}</Link>)}</details> : null}
            {usage?.insufficient_data.length ? <details className={styles.usageGroup}><summary>Dados insuficientes ({usage.insufficient_data.length})</summary>{usage.insufficient_data.map((item) => <Link to={`/applications/${item.application_id}`} key={item.application_id}>{item.display_name}</Link>)}</details> : null}
            {usage && <p className={styles.usageNote}>Inventário: {usage.usage_kinds.web} web · {usage.usage_kinds.api} APIs · {usage.usage_kinds.worker} workers · {usage.usage_kinds.infrastructure} infraestrutura · {usage.usage_kinds.unknown} sem tipo confirmado. Apenas web e APIs com rota entram no ranking.</p>}
          </Panel>
          <div className={styles.links}><Link to='/applications'>Investigar aplicações</Link><Link to='/database'>Abrir Top 10 SQL</Link></div>
        </>}
        {mode === 'technical' && <>
        <MetricGrid metrics={[
          { label: 'CPU', value: formatPercentage(cpu ?? null), description: 'Utilização atual do host' },
          { label: 'RAM', value: formatPercentage(memory ?? null), description: remote ? 'Uso reportado pelo agente' : overview ? `${formatBytes(overview.memory.used_bytes)} de ${formatBytes(overview.memory.total_bytes)}` : 'Aguardando amostra' },
          { label: 'Armazenamento', value: remote ? '—' : overview ? formatPercentage(overview.disk.percent) : '—', description: remote ? 'Não incluído no snapshot remoto' : overview ? `${formatBytes(overview.disk.used_bytes)} usados` : 'Aguardando amostra' },
          { label: 'Uptime', value: remote ? '—' : overview ? formatUptime(overview.uptime_seconds) : '—', description: remote ? 'Não incluído no snapshot remoto' : overview?.hostname ?? 'Aguardando amostra' },
          { label: 'MySQL', value: mysqlStatus, description: mysql?.message ?? 'Status da coleta MySQL' },
          { label: 'Aplicações', value: appItems.length ? String(appItems.length) : applications ? '0' : '—', description: `${online} online · ${offline} indisponíveis` },
          { label: 'Requisições hoje', value: requestTotal === null ? '—' : requestTotal.toLocaleString('pt-BR'), description: requestTotal === null ? 'Telemetria HTTP indisponível' : 'Soma das aplicações monitoradas' },
        ]} />
        <p className={styles.updated}>Última amostra: {remote ? snapshot?.observed_at ? formatDateTime(snapshot.observed_at) : '—' : overview?.sampled_at ? formatDateTime(overview.sampled_at) : '—'}</p>
        <Panel title='Saúde das coletas' description='Estado reportado pelos coletores do Sentinel.'>
          {remote && snapshot ? <div className={styles.collectors}>{Object.entries(snapshot.collectors).map(([key, value]) => {
            const state = typeof value === 'string' ? value : value && typeof value === 'object' ? Object.entries(value).map(([name, status]) => `${name}: ${String(status)}`).join(' · ') : 'indisponível';
            return <div className={styles.collector} key={key}><span className={`${styles.dot} ${state.includes('available') || state.includes('online') ? styles.good : styles.bad}`} /><span>{labels[key] ?? key}</span><strong>{state}</strong></div>;
          })}</div> : diagnostics ? <div className={styles.collectors}>{Object.entries(diagnostics.collectors).map(([key, collector]) => <div className={styles.collector} key={key}>
            <span className={`${styles.dot} ${collector.state === 'available' || collector.state === 'online' ? styles.good : collector.state === 'disabled' ? styles.muted : styles.bad}`} />
            <span>{labels[key] ?? key}</span><strong>{collector.state}</strong>
            {key === 'nginx_log' && collector.sources?.map((source) => <small key={source.id ?? source.state}>Fonte {source.id ?? 'não configurada'}: {source.state} · {source.processed_events} eventos · {source.rejected_events} rejeitados · {source.uncorrelated_events} sem aplicação</small>)}
          </div>)}</div> : <EmptyState title='Diagnóstico indisponível' description={diagnosticsError ?? 'Aguardando primeira coleta.'} />}
        </Panel>
        <Panel title='Tendências do host' description='Médias e picos diários persistidos.'>
          {history ? <div className={styles.ranking}>{Object.entries(history.host_history).map(([metric, values]) => <div key={metric}><span>{metric.replace('_percent', '')}</span><strong>{values.at(-1) ? `${values.at(-1)!.average.toFixed(1)}% média · ${values.at(-1)!.maximum.toFixed(1)}% pico` : 'Sem amostras'}</strong></div>)}</div> : <EmptyState title='Histórico indisponível' description={historyError ?? 'Aguardando dados agregados.'} />}
        </Panel>
        <div className={styles.links}><Link to='/applications'>Ver aplicações</Link><Link to='/database'>Ver MySQL</Link><Link to='/server'>Ver servidor</Link></div>
        </>}
      </>}
    </PageContainer>
  );
}
