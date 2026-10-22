import { useMemo, useState } from 'react';
import { useHostContext } from '../../../../core/hosts/HostContext';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { formatBytes, formatRate, formatUptime } from '../../helpers/database-format';
import { useDatabasePageData, useDatabaseResource } from '../../hooks/use-database-page-data';
import type { DatabaseQueryDigestItem, DatabaseQueryDigestParameters } from '../../queries/get-database-query-digests/get-database-query-digests.model';
import { databaseMonitoringService } from '../../services/database-monitoring.service';
import styles from './DatabasePage.module.css';

function DigestTable({ items }: { items: DatabaseQueryDigestItem[] }) {
  if (!items.length) return <EmptyState title='Ranking indisponível' description='Performance Schema sem amostra disponível.' />;
  return <div className={styles.tableScroll}><table className={styles.table}>
    <thead><tr><th>Tipo</th><th>Consulta normalizada</th><th>Execuções</th><th>Tempo total</th><th>Tempo médio</th><th>Linhas examinadas</th></tr></thead>
    <tbody>{items.map((item, index) => <tr key={item.digest ?? index}>
      <td>{item.statement_type}{item.high_cost && <strong className={styles.cost}> · Custosa</strong>}</td><td><code>{item.query}</code></td>
      <td>{item.executions.toLocaleString('pt-BR')}</td><td>{formatRate(item.timing.total_ms)} ms</td><td>{formatRate(item.timing.average_ms)} ms</td><td>{item.rows.examined ?? '—'}</td>
    </tr>)}</tbody>
  </table></div>;
}

export function DatabasePage() {
  const [sort, setSort] = useState<NonNullable<DatabaseQueryDigestParameters['sort']>>('total_ms');
  const [direction, setDirection] = useState<'asc' | 'desc'>('desc');
  const { overview: localOverview, timeseries: timeseriesResource } = useDatabasePageData();
  const { selected, snapshot } = useHostContext();
  const remote = selected?.mode === 'agent';
  const rankingStream = useMemo(() => databaseMonitoringService.watchQueryDigests({ page: 1, pageSize: 10, sort, direction }), [sort, direction]);
  const ranking = useDatabaseResource(rankingStream);
  const overview = remote ? snapshot?.mysql ?? null : localOverview.data;
  const series = timeseriesResource.data;

  if (!overview) return <PageContainer title='MySQL' description='Desempenho, atividade e consultas custosas.'>{localOverview.error ? <EmptyState title='Monitoramento indisponível' description={localOverview.error} /> : <LoadingState message='Aguardando primeira amostra MySQL…' />}</PageContainer>;
  const queryPoints = (series?.items ?? []).flatMap((point) => point.queries_per_second === null ? [] : [{ label: new Date(point.timestamp).toLocaleTimeString('pt-BR'), value: point.queries_per_second }]);
  const connectionPoints = (series?.items ?? []).flatMap((point) => point.connections === null ? [] : [{ label: new Date(point.timestamp).toLocaleTimeString('pt-BR'), value: point.connections }]);
  const tone = overview.status === 'online' ? 'success' : overview.status === 'offline' ? 'danger' : 'warning';
  const changeSort = (next: NonNullable<DatabaseQueryDigestParameters['sort']>) => {
    if (next === sort) setDirection((current) => current === 'desc' ? 'asc' : 'desc');
    else { setSort(next); setDirection('desc'); }
  };

  return <PageContainer title='MySQL' description='Resumo de desempenho e Top 10 consultas SQL custosas.'>
    {remote && <p className={styles.error}>Host remoto · gráficos históricos e ranking SQL não estão incluídos no snapshot do agente.</p>}
    {localOverview.error && !remote && <p className={styles.error}>{localOverview.error}</p>}
    <div className={styles.instance}><span className={styles.icon}>DB</span><div><h2>MySQL / MariaDB</h2><p>{overview.message} · Atualizado {new Date(overview.sampled_at).toLocaleString('pt-BR')}</p></div><StatusBadge tone={tone}>{overview.status}</StatusBadge></div>
    {overview.status === 'disabled' ? <EmptyState title='MySQL desabilitado' description='O coletor MySQL não está habilitado neste host.' /> : <>
      <MetricGrid metrics={[
        { label: 'Queries/s', value: formatRate(overview.queries.per_second), description: 'Taxa observada pelo servidor' },
        { label: 'Conexões', value: formatRate(overview.connections.current), description: `Máximo: ${formatRate(overview.connections.max)}` },
        { label: 'CPU', value: formatRate(overview.process?.cpu_percent ?? null), unit: overview.process ? '%' : undefined, description: overview.process?.name ?? 'Indisponível' },
        { label: 'RAM', value: formatBytes(overview.process?.memory_bytes ?? null), description: 'Memória do processo MySQL' },
        { label: 'Uptime', value: formatUptime(overview.server.uptime_seconds), description: overview.server.version ?? 'Versão indisponível' },
        { label: 'Consultas lentas', value: formatRate(overview.queries.slow_queries_total), description: 'Contador informado pelo servidor' },
      ]} />
      <Panel title='Atividade geral' description='Taxas reportadas pela instância MySQL.'>
        <p>SELECT {formatRate(overview.queries.selects_per_second)}/s · INSERT {formatRate(overview.queries.inserts_per_second)}/s · UPDATE {formatRate(overview.queries.updates_per_second)}/s · DELETE {formatRate(overview.queries.deletes_per_second)}/s</p>
        {!remote && queryPoints.length > 0 && <TimeSeriesChart points={queryPoints} label='Queries por segundo' unit='queries/s' />}
        {!remote && connectionPoints.length > 0 && <TimeSeriesChart points={connectionPoints} label='Conexões' unit='conexões' />}
      </Panel>
      <Panel title='Top 10 consultas SQL' description='Ordene por tempo total, médio ou número de execuções.'>
        {remote ? <EmptyState title='Ranking remoto indisponível' description='O agente envia apenas o resumo MySQL neste snapshot.' /> : <>
          <div className={styles.sortControls}>{([['total_ms', 'Tempo total'], ['average_ms', 'Tempo médio'], ['executions', 'Execuções']] as const).map(([key, label]) => <button className={sort === key ? styles.selected : ''} key={key} onClick={() => changeSort(key)}>{label}{sort === key ? direction === 'desc' ? ' ↓' : ' ↑' : ''}</button>)}</div>
          {ranking.error ? <EmptyState title='Ranking SQL indisponível' description={ranking.error} /> : ranking.data ? <DigestTable items={ranking.data.items.slice(0, 10)} /> : <LoadingState message='Aguardando Performance Schema…' />}
          {ranking.data?.sampled_at && <p className={styles.updated}>Atualizado {new Date(ranking.data.sampled_at).toLocaleString('pt-BR')}</p>}
        </>}
      </Panel>
    </>}
  </PageContainer>;
}
