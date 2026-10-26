import { useEffect, useMemo, useState } from 'react';
import { useHostContext } from '../../../../core/hosts/HostContext';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { formatBytes, formatRate, formatSqlDateTime, formatSqlDuration, formatSqlTime, formatUptime, sortSqlDigests } from '../../helpers/database-format';
import { useDatabasePageData, useDatabaseResource } from '../../hooks/use-database-page-data';
import type { DatabaseQueryDigestItem, DatabaseQueryDigestParameters } from '../../queries/get-database-query-digests/get-database-query-digests.model';
import { databaseMonitoringService } from '../../services/database-monitoring.service';
import styles from './DatabasePage.module.css';

type QueryGroup = 'all' | 'workload' | 'administrative' | 'sentinel';
type QuerySort = Extract<NonNullable<DatabaseQueryDigestParameters['sort']>, 'total_ms' | 'average_ms' | 'executions'>;

const ADMIN_TYPES = new Set(['COMMIT', 'ROLLBACK', 'BEGIN', 'START', 'SAVEPOINT', 'SET', 'SHOW', 'CREATE', 'ALTER', 'DROP', 'GRANT', 'REVOKE', 'FLUSH', 'KILL', 'ANALYZE', 'OPTIMIZE']);
const WORKLOAD_TYPES = new Set(['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'REPLACE', 'CALL']);

function groupFor(item: DatabaseQueryDigestItem): Exclude<QueryGroup, 'all'> | 'other' {
  if (item.origin === 'sentinel') return 'sentinel';
  if (item.transactional || ADMIN_TYPES.has(item.statement_type.toUpperCase())) return 'administrative';
  if (WORKLOAD_TYPES.has(item.statement_type.toUpperCase())) return 'workload';
  return 'other';
}

function sqlForDisplay(query: string) {
  return query.replace(/\s+/g, ' ').trim()
    .replace(/\b(SELECT|FROM|WHERE|GROUP BY|ORDER BY|HAVING|LIMIT|VALUES|SET|RETURNING|JOIN|LEFT JOIN|INNER JOIN)\b/gi, '\n$1')
    .replace(/,\s*/g, ',\n  ').trim();
}

function DigestTable({ items, onSelect }: { items: DatabaseQueryDigestItem[]; onSelect: (item: DatabaseQueryDigestItem) => void }) {
  if (!items.length) return <EmptyState title='Nenhuma consulta neste grupo' description='A coleta atual do Performance Schema não retornou itens para este filtro.' />;
  return <div className={styles.tableScroll}><table className={styles.table}>
    <thead><tr><th>Tipo</th><th>Tabela</th><th>Execuções</th><th>Tempo médio</th><th>Tempo acumulado</th></tr></thead>
    <tbody>{items.map((item, index) => {
      return <tr key={item.digest ?? `${item.statement_type}:${index}`} onClick={() => onSelect(item)} tabIndex={0} onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(item); } }} className={styles.queryRow}>
        <td><button className={styles.queryButton} type='button' onClick={() => onSelect(item)}><strong>{item.statement_type}</strong></button></td>
        <td>{item.tables === null ? 'Não identificada' : item.tables.length ? item.tables.join(', ') : 'Não se aplica'}</td>
        <td>{item.executions.toLocaleString('pt-BR')}</td>
        <td><strong className={styles.primaryDuration}>{formatSqlDuration(item.timing.average_ms)}</strong></td>
        <td><strong className={styles.primaryDuration}>{formatSqlDuration(item.timing.total_ms)}</strong></td>
      </tr>;
    })}</tbody>
  </table></div>;
}

export function DatabasePage() {
  const [sort, setSort] = useState<QuerySort>('average_ms');
  const [direction, setDirection] = useState<'asc' | 'desc'>('desc');
  const [group, setGroup] = useState<QueryGroup>('workload');
  const [selectedQuery, setSelectedQuery] = useState<DatabaseQueryDigestItem | null>(null);
  const [detail, setDetail] = useState<DatabaseQueryDigestItem | null>(null);
  const { overview: localOverview, timeseries: timeseriesResource } = useDatabasePageData();
  const { selected, snapshot } = useHostContext();
  const remote = selected?.mode === 'agent';
  const rankingStream = useMemo(() => databaseMonitoringService.watchQueryDigests({ page: 1, pageSize: 100, sort, direction }), [sort, direction]);
  const ranking = useDatabaseResource(rankingStream);
  const overview = remote ? snapshot?.mysql ?? null : localOverview.data;
  const series = timeseriesResource.data;
  const rankedItems = useMemo(() => {
    const all = [...(ranking.data?.items ?? []), ...(ranking.data?.transactional_items ?? [])];
    return sortSqlDigests(all.filter((item) => group === 'all' || groupFor(item) === group), sort, direction);
  }, [ranking.data, sort, direction, group]);

  useEffect(() => {
    if (!selectedQuery) { setDetail(null); return; }
    setDetail(selectedQuery);
    if (!selectedQuery.digest) return;
    const subscription = databaseMonitoringService.getQueryDigestDetail(selectedQuery.digest).subscribe({
      next: (response) => {
        setDetail(response.digest ?? selectedQuery);
      },
      error: () => setDetail(selectedQuery),
    });
    return () => subscription.unsubscribe();
  }, [selectedQuery]);

  if (!overview) return <PageContainer title='MySQL' description='Desempenho, atividade e consultas custosas.'>{localOverview.error ? <EmptyState title='Monitoramento indisponível' description={localOverview.error} /> : <LoadingState message='Aguardando primeira amostra MySQL…' />}</PageContainer>;
  const queryPoints = (series?.items ?? []).flatMap((point) => point.queries_per_second === null ? [] : [{ label: formatSqlTime(point.timestamp), value: point.queries_per_second }]);
  const connectionPoints = (series?.items ?? []).flatMap((point) => point.connections === null ? [] : [{ label: formatSqlTime(point.timestamp), value: point.connections }]);
  const tone = overview.status === 'online' ? 'success' : overview.status === 'offline' ? 'danger' : 'warning';
  const changeSort = (next: QuerySort) => {
    if (next === sort) setDirection((current) => current === 'desc' ? 'asc' : 'desc');
    else { setSort(next); setDirection('desc'); }
  };
  return <PageContainer title='MySQL' description='Desempenho e consultas SQL do Performance Schema.'>
    {remote && <p className={styles.error}>Host remoto · resumo disponível; ranking SQL não está incluído no snapshot do agente.</p>}
    {localOverview.error && !remote && <p className={styles.error}>{localOverview.error}</p>}
    <div className={styles.instance}><span className={styles.icon}>DB</span><div><h2>MySQL / MariaDB</h2><p>{overview.message} · Atualizado {formatSqlDateTime(overview.sampled_at)}</p></div><StatusBadge tone={tone}>{overview.status}</StatusBadge></div>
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
      <Panel title='Top 10 consultas SQL' description='Operação, tabela e tempo de execução das consultas.'>
        {remote ? <EmptyState title='Ranking remoto indisponível' description='O agente envia apenas o resumo MySQL neste snapshot.' /> : <>
          <div className={styles.queryToolbar}>
            <div className={styles.sortControls} aria-label='Ordenar consultas'>{([['average_ms', 'Tempo médio'], ['total_ms', 'Tempo acumulado'], ['executions', 'Execuções']] as const).map(([key, label]) => <button aria-pressed={sort === key} className={sort === key ? styles.selected : ''} key={key} onClick={() => changeSort(key)}>{label}{sort === key ? direction === 'desc' ? ' ↓' : ' ↑' : ''}</button>)}</div>
            <label className={styles.groupControl}>Grupo<select value={group} onChange={(event) => setGroup(event.target.value as QueryGroup)}><option value='workload'>Consultas de negócio*</option><option value='all'>Todas</option><option value='sentinel'>Monitoramento interno (heurístico)</option><option value='administrative'>Transacionais e administrativas</option></select></label>
          </div>
          {ranking.error ? <EmptyState title='Ranking SQL indisponível' description={ranking.error} />
            : !ranking.data ? <LoadingState message='Aguardando Performance Schema…' />
            : ranking.data.status !== 'available' ? <EmptyState title='Ranking SQL indisponível' description={ranking.data.message} />
            : <DigestTable items={rankedItems} onSelect={setSelectedQuery} />}
          {ranking.data?.sampled_at && <p className={styles.updated}>Snapshot atualizado {formatSqlDateTime(ranking.data.sampled_at)}</p>}
        </>}
      </Panel>
    </>}
    {selectedQuery && detail && <div className={styles.modalBackdrop} role='presentation' onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedQuery(null); }}>
      <section className={styles.queryDetail} role='dialog' aria-modal='true' aria-labelledby='query-detail-title'>
        <header><h2 id='query-detail-title'>{detail.statement_type}</h2><button type='button' onClick={() => setSelectedQuery(null)} aria-label='Fechar detalhes'>Fechar</button></header>
        <pre className={styles.formattedSql}><code>{sqlForDisplay(detail.query)}</code></pre>
        <dl className={styles.detailMetrics}>
          <div><dt>Schema</dt><dd>{detail.schema ?? 'Não informado'}</dd></div><div><dt>Tabela</dt><dd>{detail.tables === null ? 'Não identificada' : detail.tables.length ? detail.tables.join(', ') : 'Não se aplica'}</dd></div><div><dt>Tipo</dt><dd>{detail.statement_type}</dd></div>
          <div><dt>Execuções</dt><dd>{detail.executions.toLocaleString('pt-BR')}</dd></div><div className={styles.highlightMetric}><dt>Tempo médio</dt><dd>{formatSqlDuration(detail.timing.average_ms)}</dd></div>
          <div><dt>Tempo acumulado</dt><dd>{formatSqlDuration(detail.timing.total_ms)}</dd></div><div><dt>Tempo máximo</dt><dd>{formatSqlDuration(detail.timing.max_ms)}</dd></div>
          <div><dt>Última execução</dt><dd>{(detail.last_execution_at ?? detail.last_seen) ? formatSqlDateTime(detail.last_execution_at ?? detail.last_seen!) : 'Não informada'}</dd></div>
        </dl>
      </section>
    </div>}
  </PageContainer>;
}
