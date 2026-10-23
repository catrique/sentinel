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

type ManagementHistory = {
  requests: { day: string; requests: number; raw_requests: number; errors_5xx: number }[];
  requests_state: string;
  requests_coverage: TrafficCoverage;
  requests_coverage_by_period: Record<'today' | '7d' | '30d', TrafficCoverage>;
  incidents: { application_id: string; started_at: string; recovered_at: string | null; duration_seconds: number | null }[];
  application_ranking: { application_id: string; display_name: string; requests: number; errors_5xx: number }[];
  least_used_applications: { application_id: string; display_name: string; requests: number; errors_5xx: number }[];
  host_history: Record<string, { period_start: string; average: number; maximum: number }[]>;
  retention_days: number;
};

const labels: Record<string, string> = {
  host: 'Host', processes: 'Processos', nginx_config: 'Configuração Nginx',
  nginx_log: 'Logs Nginx', mysql_summary: 'Resumo MySQL', mysql_ranking: 'Ranking SQL',
};

export function DashboardPage() {
  const [mode, setMode] = useState<'managerial' | 'technical'>('managerial');
  const [history, setHistory] = useState<ManagementHistory | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const { selected, snapshot, error: remoteError } = useHostContext();
  const remote = selected?.mode === 'agent';
  useEffect(() => {
    if (remote) { setHistory(null); setHistoryError(null); return; }
    const subscription = timer(0, 60_000).pipe(exhaustMap(() => queriesHandler.http
      .get<ManagementHistory>('/overview/history')
      .pipe(map((data) => ({ data })), catchError((error: unknown) => of({ error }))))).subscribe((event) => {
        if ('data' in event) { setHistory(event.data); setHistoryError(null); }
        else setHistoryError(event.error instanceof Error ? event.error.message : 'Histórico indisponível.');
      });
    return () => subscription.unsubscribe();
  }, [remote]);
  const { overview, error: hostError } = useServerOverview();
  const { applications, error: appsError } = useApplications();
  const { overview: mysqlResource } = useDatabasePageData();
  const { data: diagnostics, error: diagnosticsError } = useCollectorDiagnostics();
  const appItems = (remote ? (snapshot?.applications ?? []) : (applications ?? [])).filter((app) => app.type === 'application');
  const online = appItems.filter((app) => app.runtime_status === 'online').length;
  const offline = appItems.filter((app) => app.runtime_status === 'offline' || app.runtime_status === 'degraded').length;
  const requestTotal = appItems.reduce<number | null>((total, app) => {
    const count = app.requests_today;
    return total === null || count === null || count === undefined ? null : total + count;
  }, appItems.length ? 0 : null);
  const mysql = remote ? snapshot?.mysql : mysqlResource.data;
  const mysqlStatus = mysql?.status ?? 'unavailable';
  const cpu = remote ? snapshot?.system.cpu_percent : overview?.cpu.percent;
  const memory = remote ? snapshot?.system.memory_percent : overview?.memory.percent;
  const hasHttpHistory = !remote && Boolean(history?.requests.length);
  const hasHttpRanking = !remote && Boolean(history?.application_ranking.length);
  const mostUsedIds = new Set(history?.application_ranking.slice(0, 5).map((app) => app.application_id) ?? []);
  const leastDistinct = history?.least_used_applications.filter((app) => !mostUsedIds.has(app.application_id)) ?? [];
  const monthlyObserved = !remote && history && (history.requests.length > 0 || ['available', 'empty'].includes(history.requests_state))
    ? history.requests.reduce((sum, day) => sum + day.requests, 0) : null;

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
            { label: 'Utilização observada em 30 dias', value: monthlyObserved?.toLocaleString('pt-BR') ?? '—', description: remote ? 'Histórico remoto ainda não coletado pela Central' : history?.requests_coverage?.first_observed_hour ? `Desde ${formatDateTime(history.requests_coverage.first_observed_hour)} · cobertura parcial` : historyError ?? 'Sem tráfego observado no período · cobertura parcial' },
            { label: 'Incidentes em 30 dias', value: history?.incidents.length.toLocaleString('pt-BR') ?? '—', description: 'Quedas confirmadas por coleta contínua' },
            { label: 'Aplicações ativas', value: `${online}`, description: `${offline} offline ou degradadas` },
          ]} />
          {historyError && <p className={styles.error}>{historyError}</p>}
          {hasHttpHistory && history?.requests_state !== 'available' && <p className={styles.notice}>Histórico observado preservado. Fonte HTTP atual: {history?.requests_state ?? 'indisponível'}; a cobertura do período pode estar incompleta.</p>}
          {!hasHttpHistory && !hasHttpRanking && <p className={styles.notice}>{monthlyObserved === 0 ? 'Nenhuma requisição relevante observada no período.' : 'Telemetria HTTP sem dados válidos.'} Estado da fonte: {remote ? 'histórico remoto indisponível' : diagnostics?.collectors.nginx_log?.state ?? history?.requests_state ?? 'aguardando diagnóstico'}. Consulte a Visão Técnica para investigar a coleta.</p>}
          {hasHttpHistory && <Panel title='Tendência de utilização' description='Requisições relevantes observadas por dia em São Paulo · cobertura parcial'>
            {remote ? <EmptyState title='Histórico remoto indisponível' description='Agente ainda envia apenas snapshot atual; Central não persiste histórico remoto.' /> : history?.requests.length ? <div className={styles.trend}>{history.requests.slice(-14).map((day) => {
              const max = Math.max(1, ...history.requests.map((item) => item.requests));
              return <div className={styles.trendDay} key={day.day} title={`${day.day}: ${day.requests} requisições relevantes observadas`}><div className={styles.bar} style={{ height: `${Math.max(3, day.requests / max * 100)}%` }} /><span>{day.day.slice(8)}</span></div>;
            })}</div> : <EmptyState title='Histórico ainda não disponível' description='Os agregados aparecem após as primeiras coletas.' />}
          </Panel>}
          {hasHttpRanking && <Panel title='Aplicações mais utilizadas' description='Ranking dos últimos 30 dias, sem health checks e tráfego interno'>
            {history?.application_ranking.length ? <div className={styles.ranking}>{history.application_ranking.slice(0, 5).map((app) => <Link to={`/applications/${app.application_id}`} key={app.application_id}><span>{app.display_name}</span><strong>{app.requests.toLocaleString('pt-BR')} req.</strong></Link>)}</div> : <EmptyState title='Ranking sem dados' description='Telemetria HTTP agregada ainda não disponível.' />}
          </Panel>}
          {hasHttpRanking && leastDistinct.length > 0 && <Panel title='Aplicações menos utilizadas' description='Menores volumes observados, sem repetir as mais utilizadas'>
            <div className={styles.ranking}>{leastDistinct.map((app) => <Link to={`/applications/${app.application_id}`} key={app.application_id}><span>{app.display_name}</span><strong>{app.requests.toLocaleString('pt-BR')} req.</strong></Link>)}</div>
          </Panel>}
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
