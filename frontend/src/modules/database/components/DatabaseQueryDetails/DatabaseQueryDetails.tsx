import { useMemo } from 'react';
import { formatNumber } from '../../../../shared/utils/format';
import { useDatabaseResource } from '../../hooks/use-database-page-data';
import { databaseMonitoringService } from '../../services/database-monitoring.service';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';

const number = (value: number | null) => value === null ? '—' : formatNumber(value);
const ms = (value: number | null) => value === null ? '—' : `${number(value)} ms`;
const date = (value: string | null) => value ? new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'medium' }).format(new Date(value)) : '—';

export function DatabaseQueryDetails({ digest, onClose, onTable }: {
  digest: string;
  onClose: () => void;
  onTable: (schema: string, table: string) => void;
}) {
  const stream = useMemo(() => databaseMonitoringService.watchQueryDigestDetail(digest), [digest]);
  const resource = useDatabaseResource(stream);
  const data = resource.data;
  const query = data?.digest;
  const structure = data?.structure;
  return <section className={styles.inspector} aria-label='Detalhes da query'>
    <header className={styles.inspectorHeader}><div><h3>Detalhes da query</h3><p>{data?.message ?? 'Analisando digest…'}</p></div><button type='button' className={styles.actionButton} onClick={onClose}>Fechar</button></header>
    {resource.error && <p className={styles.compactEmpty}>{resource.error}</p>}
    {data?.status === 'available' && query ? <>
      <code className={styles.queryBlock}>{query.query}</code>
      <div className={styles.detailsGrid}>{[
        ['Banco', query.schema ?? '—'], ['Digest', query.digest ?? '—'], ['Tipo', structure?.statement_type ?? '—'], ['Execuções', number(query.executions)],
        ['Média', ms(query.timing.average_ms)], ['Máximo', ms(query.timing.max_ms)], ['Tempo total', ms(query.timing.total_ms)],
        ['Rows examined', number(query.rows.examined)], ['Rows sent', number(query.rows.sent)],
        ['Erros', number(query.errors)], ['Warnings', number(query.warnings)], ['First seen', date(query.first_seen)], ['Last seen', date(query.last_seen)],
      ].map(([label, value]) => <div className={styles.card} key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
      {structure?.status === 'available' ? <>
        <div className={styles.detailsSection}><h4>Tabelas</h4><ul className={styles.detailsList}>{structure.tables.map((item) => { const schema = item.schema ?? query.schema; return <li key={`${item.schema}.${item.table}.${item.alias}`}><button type='button' className={styles.linkButton} disabled={!schema} onClick={() => schema && onTable(schema, item.table)}>{item.schema ? `${item.schema}.` : ''}{item.table}{item.alias ? ` AS ${item.alias}` : ''}</button></li>; })}</ul></div>
        <div className={styles.detailsSection}><h4>Colunas selecionadas</h4><ul className={styles.detailsList}>{structure.selected_columns.map((item, index) => <li key={`${item.expression}-${index}`}><code>{item.expression}{item.resolved_table ? ` (${item.resolved_table}.${item.name})` : ''}</code></li>)}</ul></div>
        <div className={styles.detailsSection}><h4>Condições</h4><ul className={styles.detailsList}>{structure.where_conditions.map((item, index) => <li key={index}><code>{item.resolved_expression}</code></li>)}</ul></div>
        <div className={styles.detailsSection}><h4>JOINs</h4><ul className={styles.detailsList}>{structure.joins.map((item, index) => <li key={index}><strong>{item.join_type}</strong> {item.table?.table}<br /><code>{item.condition?.resolved_expression ?? 'Sem condição explícita'}</code></li>)}</ul></div>
        {structure.group_by.length > 0 && <div className={styles.detailsSection}><h4>GROUP BY</h4><ul className={styles.detailsList}>{structure.group_by.map((item) => <li key={item}><code>{item}</code></li>)}</ul></div>}
        {structure.order_by.length > 0 && <div className={styles.detailsSection}><h4>ORDER BY</h4><ul className={styles.detailsList}>{structure.order_by.map((item) => <li key={item}><code>{item}</code></li>)}</ul></div>}
        {structure.limit && <div className={styles.detailsSection}><h4>LIMIT</h4><code>{structure.limit}</code></div>}
        {(structure.has_subqueries || structure.ctes.length > 0) && <div className={styles.detailsSection}><h4>Estruturas adicionais</h4><p>{structure.has_subqueries ? 'Possui subquery. ' : ''}{structure.ctes.length ? `CTEs: ${structure.ctes.join(', ')}` : ''}</p></div>}
        <div className={styles.detailsSection}><h4>Índices relacionados</h4>{data.related_indexes.length ? <ul className={styles.detailsList}>{data.related_indexes.map((item) => <li key={`${item.resolved_table}.${item.column}.${item.index_name}`}><code>{item.resolved_table}.{item.column}</code> → {item.index_name} ({item.index_columns.join(', ')})</li>)}</ul> : <p className={styles.compactEmpty}>Nenhum índice simples identificado para as colunas visíveis de WHERE/JOIN.</p>}</div>
      </> : <p className={styles.compactEmpty}>{structure?.message ?? 'Análise estrutural indisponível.'}</p>}
    </> : data && <p className={styles.compactEmpty}>{data.message}</p>}
  </section>;
}
