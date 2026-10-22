import { Link } from 'react-router-dom';
import { useHostContext } from '../../../../core/hosts/HostContext';
import { useCollectorDiagnostics } from '../../../../core/hosts/use-collector-diagnostics';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { formatBytes } from '../../../../shared/formatters/format-bytes';
import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import { formatUptime } from '../../../database/helpers/database-format';
import { useApplications } from '../../../applications/hooks/use-applications';
import { useDatabasePageData } from '../../../database/hooks/use-database-page-data';
import { useServerOverview } from '../../../server/hooks/use-server-overview';
import styles from './DashboardPage.module.css';

const labels: Record<string, string> = {
  host: 'Host', processes: 'Processos', nginx_config: 'Configuração Nginx',
  nginx_log: 'Logs Nginx', mysql_summary: 'Resumo MySQL', mysql_ranking: 'Ranking SQL',
};

export function DashboardPage() {
  const { overview, error: hostError } = useServerOverview();
  const { applications, error: appsError } = useApplications();
  const { overview: mysqlResource } = useDatabasePageData();
  const { data: diagnostics, error: diagnosticsError } = useCollectorDiagnostics();
  const { selected, snapshot, error: remoteError } = useHostContext();

  const remote = selected?.mode === 'agent';
  const appItems = remote ? (snapshot?.applications ?? []) : (applications ?? []);
  const online = appItems.filter((app) => app.status === 'online').length;
  const offline = appItems.filter((app) => app.status === 'offline' || app.status === 'degraded').length;
  const requestTotal = appItems.reduce<number | null>((total, app) => {
    const count = app.requests_today;
    return total === null || count === null || count === undefined ? null : total + count;
  }, appItems.length ? 0 : null);
  const mysql = remote ? snapshot?.mysql : mysqlResource.data;
  const mysqlStatus = mysql?.status ?? 'unavailable';
  const cpu = remote ? snapshot?.system.cpu_percent : overview?.cpu.percent;
  const memory = remote ? snapshot?.system.memory_percent : overview?.memory.percent;

  return (
    <PageContainer title='Visão Geral' description={`Saúde e atividade${selected ? ` de ${selected.hostname}` : ' do host monitorado'}.`}>
      {(hostError || appsError || diagnosticsError || remoteError) && <p className={styles.error}>{hostError ?? appsError ?? diagnosticsError ?? remoteError}</p>}
      {remote && <p className={styles.notice}>Host remoto: snapshot resumido. Métricas detalhadas disponíveis apenas para o host local.</p>}
      {!remote && !overview && !hostError ? <LoadingState message='Aguardando métricas do host…' /> : remote && !snapshot ? (remoteError ? <EmptyState title='Snapshot remoto indisponível' description={remoteError} /> : <LoadingState message='Aguardando snapshot do agente…' />) : <>
        <MetricGrid metrics={[
          { label: 'CPU', value: formatPercentage(cpu ?? null), description: 'Utilização atual do host' },
          { label: 'RAM', value: formatPercentage(memory ?? null), description: remote ? 'Uso reportado pelo agente' : overview ? `${formatBytes(overview.memory.used_bytes)} de ${formatBytes(overview.memory.total_bytes)}` : 'Aguardando amostra' },
          { label: 'Armazenamento', value: remote ? '—' : overview ? formatPercentage(overview.disk.percent) : '—', description: remote ? 'Não incluído no snapshot remoto' : overview ? `${formatBytes(overview.disk.used_bytes)} usados` : 'Aguardando amostra' },
          { label: 'Uptime', value: remote ? '—' : overview ? formatUptime(overview.uptime_seconds) : '—', description: remote ? 'Não incluído no snapshot remoto' : overview?.hostname ?? 'Aguardando amostra' },
          { label: 'MySQL', value: mysqlStatus, description: mysql?.message ?? 'Status da coleta MySQL' },
          { label: 'Aplicações', value: appItems.length ? String(appItems.length) : applications ? '0' : '—', description: `${online} online · ${offline} indisponíveis` },
          { label: 'Requisições hoje', value: requestTotal === null ? '—' : requestTotal.toLocaleString('pt-BR'), description: requestTotal === null ? 'Telemetria HTTP indisponível' : 'Soma das aplicações monitoradas' },
        ]} />
        <p className={styles.updated}>Última amostra: {remote ? snapshot?.observed_at ? new Date(snapshot.observed_at).toLocaleString('pt-BR') : '—' : overview?.sampled_at ? new Date(overview.sampled_at).toLocaleString('pt-BR') : '—'}</p>
        <Panel title='Saúde das coletas' description='Estado reportado pelos coletores do Sentinel.'>
          {remote && snapshot ? <div className={styles.collectors}>{Object.entries(snapshot.collectors).map(([key, value]) => {
            const state = typeof value === 'string' ? value : value && typeof value === 'object' ? Object.entries(value).map(([name, status]) => `${name}: ${String(status)}`).join(' · ') : 'indisponível';
            return <div className={styles.collector} key={key}><span className={`${styles.dot} ${state.includes('available') || state.includes('online') ? styles.good : styles.bad}`} /><span>{labels[key] ?? key}</span><strong>{state}</strong></div>;
          })}</div> : diagnostics ? <div className={styles.collectors}>{Object.entries(diagnostics.collectors).map(([key, collector]) => <div className={styles.collector} key={key}>
            <span className={`${styles.dot} ${collector.state === 'available' || collector.state === 'online' ? styles.good : collector.state === 'disabled' ? styles.muted : styles.bad}`} />
            <span>{labels[key] ?? key}</span><strong>{collector.state}</strong>
          </div>)}</div> : <EmptyState title='Diagnóstico indisponível' description={diagnosticsError ?? 'Aguardando primeira coleta.'} />}
        </Panel>
        <div className={styles.links}><Link to='/applications'>Ver aplicações</Link><Link to='/database'>Ver MySQL</Link><Link to='/server'>Ver servidor</Link></div>
      </>}
    </PageContainer>
  );
}
