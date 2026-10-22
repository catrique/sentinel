import { useEffect, useMemo, useState } from 'react';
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

function sourceLabel(item: DatabaseQueryDigestItem): { label: string; tone: 'success' | 'warning' | 'neutral' } {
  if (item.source_application && item.source_confidence === 'high') return { label: `Confirmada · ${item.source_application}`, tone: 'success' };
  if (item.source_application && ['medium', 'low'].includes(item.source_confidence)) return { label: `Provável · ${item.source_application}`, tone: 'warning' };
  if (item.origin === 'sentinel') return { label: 'Provável · Sentinel', tone: 'warning' };
  return { label: 'Não identificada', tone: 'neutral' };
}

function sqlForDisplay(query: string) {
  return query.replace(/\s+/g, ' ').trim()
    .replace(/\b(SELECT|FROM|WHERE|GROUP BY|ORDER BY|HAVING|LIMIT|VALUES|SET|RETURNING|JOIN|LEFT JOIN|INNER JOIN)\b/gi, '\n$1')
    .replace(/,\s*/g, ',\n  ').trim();
}

function DigestTable({ items, onSelect }: { items: DatabaseQueryDigestItem[]; onSelect: (item: DatabaseQueryDigestItem) => void }) {
  if (!items.length) return <EmptyState title='Nenhuma consulta neste grupo' description='A coleta atual do Performance Schema não retornou itens para este filtro.' />;
  const maxExamined = Math.max(0, ...items.map((item) => item.rows.examined ?? 0));
  return <div className={styles.tableScroll}><table className={styles.table}>
    <thead><tr><th>Consulta</th><th>Origem</th><th>Execuções</th><th>Total / médio</th><th>Linhas examinadas</th></tr></thead>
    <tbody>{items.map((item, index) => {
      const source = sourceLabel(item);
      const recentExecution = item.last_execution_at ?? item.last_seen;
      const rowsOutlier = items.length > 1 && maxExamined > 0 && item.rows.examined === maxExamined;
      return <tr key={item.digest ?? `${item.statement_type}:${index}`} onClick={() => onSelect(item)} tabIndex={0} onKeyDown={(event) => { if (event.key === 'Enter') onSelect(item); }} className={styles.queryRow}>
        <td><button className={styles.queryButton} type='button' onClick={() => onSelect(item)}><strong>{item.statement_type}</strong><code>{sqlForDisplay(item.query)}</code><small>{item.schema ?? 'Schema não informado'}{recentExecution ? ` · última execução ${new Date(recentExecution).toLocaleString('pt-BR')}` : ''}</small></button>
          {item.high_cost && <span className={styles.cost}>Acima do limite configurado</span>}</td>
        <td><StatusBadge tone={source.tone}>{source.label}</StatusBadge><small className={styles.sourceMethod}>{(item.source_identification_method ?? 'not_identified').replaceAll('_', ' ')}</small></td>
        <td>{item.executions.toLocaleString('pt-BR')}</td>
        <td>{formatRate(item.timing.total_ms)} ms<small className={styles.subValue}>{formatRate(item.timing.average_ms)} ms médio</small></td>
        <td>{item.rows.examined?.toLocaleString('pt-BR') ?? '—'}{rowsOutlier && <small className={styles.subValue}>Maior volume deste ranking</small>}</td>
      </tr>;
    })}</tbody>
  </table></div>;
}

export function DatabasePage() {
  const [sort, setSort] = useState<QuerySort>('total_ms');
  const [direction, setDirection] = useState<'asc' | 'desc'>('desc');
  const [group, setGroup] = useState<QueryGroup>('all');
  const [selectedQuery, setSelectedQuery] = useState<DatabaseQueryDigestItem | null>(null);
  const [detail, setDetail] = useState<DatabaseQueryDigestItem | null>(null);
  const [detailMessage, setDetailMessage] = useState<string | null>(null);
  const { overview: localOverview, timeseries: timeseriesResource } = useDatabasePageData();
  const { selected, snapshot } = useHostContext();
  const remote = selected?.mode === 'agent';
  const rankingStream = useMemo(() => databaseMonitoringService.watchQueryDigests({ page: 1, pageSize: 100, sort, direction }), [sort, direction]);
  const ranking = useDatabaseResource(rankingStream);
  const overview = remote ? snapshot?.mysql ?? null : localOverview.data;
  const series = timeseriesResource.data;
  const rankedItems = useMemo(() => {
    const all = [...(ranking.data?.items ?? []), ...(ranking.data?.transactional_items ?? [])];
    const key = (item: DatabaseQueryDigestItem) => sort === 'executions' ? item.executions : item.timing[sort];
    return all.filter((item) => group === 'all' || groupFor(item) === group)
      .sort((a, b) => ((key(a) ?? 0) - (key(b) ?? 0)) * (direction === 'desc' ? -1 : 1)).slice(0, 10);
  }, [ranking.data, sort, direction, group]);

  useEffect(() => {
    if (!selectedQuery) { setDetail(null); setDetailMessage(null); return; }
    setDetail(selectedQuery);
    if (!selectedQuery.digest) { setDetailMessage('Digest não disponível; exibindo somente dados do ranking atual.'); return; }
    setDetailMessage('Carregando detalhe do último snapshot…');
    const subscription = databaseMonitoringService.getQueryDigestDetail(selectedQuery.digest).subscribe({
      next: (response) => {
        setDetail(response.digest ?? selectedQuery);
        setDetailMessage(response.status === 'available' ? response.message : response.message || 'Detalhe indisponível no snapshot atual.');
      },
      error: () => setDetailMessage('Detalhe técnico indisponível. O ranking atual permanece visível.'),
    });
    return () => subscription.unsubscribe();
  }, [selectedQuery]);

  if (!overview) return <PageContainer title='MySQL' description='Desempenho, atividade e consultas custosas.'>{localOverview.error ? <EmptyState title='Monitoramento indisponível' description={localOverview.error} /> : <LoadingState message='Aguardando primeira amostra MySQL…' />}</PageContainer>;
  const queryPoints = (series?.items ?? []).flatMap((point) => point.queries_per_second === null ? [] : [{ label: new Date(point.timestamp).toLocaleTimeString('pt-BR'), value: point.queries_per_second }]);
  const connectionPoints = (series?.items ?? []).flatMap((point) => point.connections === null ? [] : [{ label: new Date(point.timestamp).toLocaleTimeString('pt-BR'), value: point.connections }]);
  const tone = overview.status === 'online' ? 'success' : overview.status === 'offline' ? 'danger' : 'warning';
  const changeSort = (next: QuerySort) => {
    if (next === sort) setDirection((current) => current === 'desc' ? 'asc' : 'desc');
    else { setSort(next); setDirection('desc'); }
  };
  return <PageContainer title='MySQL' description='Desempenho e consultas SQL do Performance Schema.'>
    {remote && <p className={styles.error}>Host remoto · resumo disponível; ranking SQL não está incluído no snapshot do agente.</p>}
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
      <Panel title='Top 10 consultas SQL' description='Ordene pelo acumulado do Performance Schema e abra uma consulta para ver evidências.'>
        {remote ? <EmptyState title='Ranking remoto indisponível' description='O agente envia apenas o resumo MySQL neste snapshot.' /> : <>
          <div className={styles.queryToolbar}>
            <div className={styles.sortControls} aria-label='Ordenar consultas'>{([['total_ms', 'Tempo total'], ['average_ms', 'Tempo médio'], ['executions', 'Execuções']] as const).map(([key, label]) => <button aria-pressed={sort === key} className={sort === key ? styles.selected : ''} key={key} onClick={() => changeSort(key)}>{label}{sort === key ? direction === 'desc' ? ' ↓' : ' ↑' : ''}</button>)}</div>
            <label className={styles.groupControl}>Origem<select value={group} onChange={(event) => setGroup(event.target.value as QueryGroup)}><option value='all'>Todas</option><option value='workload'>Consultas de aplicação*</option><option value='administrative'>Administrativas</option><option value='sentinel'>Sentinel</option></select></label>
          </div>
          <p className={styles.rankingNote}>Contadores acumulados desde início ou reset do Performance Schema, não do dia. *Grupo de workload não prova aplicação de origem.</p>
          {ranking.error ? <EmptyState title='Ranking SQL indisponível' description={ranking.error} />
            : !ranking.data ? <LoadingState message='Aguardando Performance Schema…' />
            : ranking.data.status !== 'available' ? <EmptyState title='Ranking SQL indisponível' description={ranking.data.message} />
            : <DigestTable items={rankedItems} onSelect={setSelectedQuery} />}
          {ranking.data?.coverage_limited && <p className={styles.rankingNote}>Ranking limitado aos digests mais relevantes disponíveis.</p>}
          {ranking.data?.sampled_at && <p className={styles.updated}>Snapshot atualizado {new Date(ranking.data.sampled_at).toLocaleString('pt-BR')}</p>}
        </>}
      </Panel>
    </>}
    {selectedQuery && detail && <div className={styles.modalBackdrop} role='presentation' onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedQuery(null); }}>
      <section className={styles.queryDetail} role='dialog' aria-modal='true' aria-labelledby='query-detail-title'>
        <header><div><h2 id='query-detail-title'>{detail.statement_type} · detalhe SQL</h2><p>{detailMessage}</p></div><button type='button' onClick={() => setSelectedQuery(null)} aria-label='Fechar detalhes'>Fechar</button></header>
        <div className={styles.detailBadges}><StatusBadge tone={sourceLabel(detail).tone}>{sourceLabel(detail).label}</StatusBadge><StatusBadge tone={detail.origin === 'sentinel' ? 'info' : 'neutral'}>{detail.origin === 'sentinel' ? 'Possível consulta do Sentinel' : groupFor(detail) === 'administrative' ? 'Administrativa' : 'Origem não identificada'}</StatusBadge></div>
        <pre className={styles.formattedSql}><code>{sqlForDisplay(detail.query)}</code></pre>
        <dl className={styles.detailMetrics}>
          <div><dt>Schema</dt><dd>{detail.schema ?? 'Não informado'}</dd></div><div><dt>Tipo</dt><dd>{detail.statement_type}{detail.transactional ? ' · transacional' : ''}</dd></div>
          <div><dt>Execuções</dt><dd>{detail.executions.toLocaleString('pt-BR')}</dd></div><div><dt>Tempo total</dt><dd>{formatRate(detail.timing.total_ms)} ms</dd></div>
          <div><dt>Tempo médio</dt><dd>{formatRate(detail.timing.average_ms)} ms</dd></div><div><dt>Tempo máximo</dt><dd>{formatRate(detail.timing.max_ms)} ms</dd></div>
          <div><dt>Linhas examinadas</dt><dd>{detail.rows.examined?.toLocaleString('pt-BR') ?? '—'}</dd></div><div><dt>Última execução</dt><dd>{(detail.last_execution_at ?? detail.last_seen) ? new Date(detail.last_execution_at ?? detail.last_seen!).toLocaleString('pt-BR') : 'Não informada'}</dd></div>
        </dl>
        <div className={styles.evidence}><strong>Identificação</strong><p>Método: {(detail.source_identification_method ?? 'not_identified').replaceAll('_', ' ')} · confiança: {detail.source_confidence ?? 'none'}</p>
          <p>{detail.source_application ? `Aplicação: ${detail.source_application}` : 'Aplicação de origem não identificada pelas fontes disponíveis.'}</p>
          <p>{detail.endpoint && !['Não identificado', 'NÃ£o identificado'].includes(detail.endpoint) ? `Endpoint rastreado: ${detail.endpoint}` : 'Endpoint requer instrumentação explícita da aplicação; Sentinel não infere endpoint por horário.'}</p>
          {detail.high_cost && <p className={styles.cost}>Tempo médio excede o limite de custo configurado. Indicador pede revisão; não confirma problema por si só.</p>}
          {detail.rows.examined !== null && detail.rows.sent !== null && detail.rows.examined > detail.rows.sent && <p>Consulta examinou mais linhas do que retornou; avalie índice e seletividade conforme contexto.</p>}
        </div>
      </section>
    </div>}
  </PageContainer>;
}
