import { useMemo } from 'react';
import { formatNumber } from '../../../../shared/utils/format';
import { formatBytes } from '../../helpers/database-format';
import { useDatabaseResource } from '../../hooks/use-database-page-data';
import { databaseMonitoringService } from '../../services/database-monitoring.service';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';

const number = (value: number | null) => value === null ? '—' : formatNumber(value);

export function DatabaseTableDetails({ schema, table, onClose, onQueryDetails }: {
  schema: string;
  table: string;
  onClose: () => void;
  onQueryDetails: (digest: string) => void;
}) {
  const detailStream = useMemo(() => databaseMonitoringService.watchTableDetail(schema, table), [schema, table]);
  const queryStream = useMemo(() => databaseMonitoringService.watchTableQueries(schema, table), [schema, table]);
  const detail = useDatabaseResource(detailStream);
  const queries = useDatabaseResource(queryStream);
  const data = detail.data;
  return <section className={styles.inspector} aria-label={`Detalhes da tabela ${schema}.${table}`}>
    <header className={styles.inspectorHeader}><div><h3>{schema}.{table}</h3><p>{data?.message ?? 'Carregando metadata…'}</p></div><button type='button' className={styles.actionButton} onClick={onClose}>Fechar</button></header>
    {detail.error && <p className={styles.compactEmpty}>{detail.error}</p>}
    {data?.status === 'available' && data.table ? <>
      <div className={styles.detailsGrid}>{[
        ['Banco', data.table.schema], ['Tabela', data.table.table],
        ['Engine', data.table.engine ?? '—'], ['Linhas estimadas', number(data.table.rows_estimate)],
        ['Dados', formatBytes(data.table.data_bytes)], ['Índices', formatBytes(data.table.index_bytes)],
        ['Total', formatBytes(data.table.total_bytes)], ['Espaço livre', formatBytes(data.table.data_free_bytes)],
      ].map(([label, value]) => <div className={styles.card} key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>

      <div className={styles.detailsSection}><h4>Colunas</h4>
        {data.columns_status === 'available' ? (data.columns.length ? <div className={styles.scroll}><table className={styles.table}><caption>Colunas de {schema}.{table}</caption><thead><tr><th>Pos.</th><th>Nome</th><th>Tipo</th><th>Nullable</th><th>Default</th><th>PK</th><th>Auto increment</th></tr></thead><tbody>{data.columns.map((column) => <tr key={column.name}><td className={styles.numeric}>{column.ordinal_position}</td><td><code>{column.name}</code></td><td><code>{column.column_type || column.data_type}</code></td><td>{column.nullable ? 'Sim' : 'Não'}</td><td>Não exposto</td><td>{column.primary_key ? 'Sim' : 'Não'}</td><td>{column.auto_increment ? 'Sim' : 'Não'}</td></tr>)}</tbody></table></div> : <p className={styles.compactEmpty}>Nenhuma coluna visível na metadata.</p>) : <p className={styles.compactEmpty}>Metadata de colunas indisponível.</p>}
      </div>

      <div className={styles.detailsSection}><h4>Índices</h4>
        {data.indexes_status === 'available' ? (data.indexes.length ? <div className={styles.scroll}><table className={styles.table}><caption>Índices de {schema}.{table}</caption><thead><tr><th>Índice</th><th>Tipo</th><th>Unique</th><th>Colunas em ordem</th></tr></thead><tbody>{data.indexes.map((index) => <tr key={index.name}><td><code>{index.name}</code></td><td>{index.index_type ?? '—'}</td><td>{index.unique ? 'Sim' : 'Não'}</td><td><code>{index.columns.map((column) => `${column.position}. ${column.name}`).join(', ')}</code></td></tr>)}</tbody></table></div> : <p className={styles.compactEmpty}>Nenhum índice visível.</p>) : <p className={styles.compactEmpty}>Metadata de índices indisponível.</p>}
      </div>

      <div className={styles.detailsSection}><h4>Atividade</h4>
        {data.activity ? <div className={styles.detailsGrid}>{[
          ['Reads', number(data.activity.reads)], ['Writes', number(data.activity.writes)], ['Fetches', number(data.activity.fetches)],
          ['Inserts', number(data.activity.inserts)], ['Updates', number(data.activity.updates)], ['Deletes', number(data.activity.deletes)],
          ['Tempo acumulado', data.activity.total_wait_ms === null ? '—' : `${number(data.activity.total_wait_ms)} ms`],
        ].map(([label, value]) => <div className={styles.card} key={label}><span>{label}</span><strong>{value}</strong></div>)}</div> : <p className={styles.compactEmpty}>Atividade indisponível no Performance Schema.</p>}
      </div>

      <div className={styles.detailsSection}><h4>Queries que utilizam esta tabela</h4>
        {queries.data?.status === 'available' && queries.data.items.length ? <div className={styles.scroll}><table className={styles.table}><caption>Digests relacionados a {schema}.{table}</caption><thead><tr><th>Query</th><th>Execuções</th><th>Média</th><th>Máx.</th><th>Total</th><th>Ação</th></tr></thead><tbody>{queries.data.items.map((query) => <tr key={query.digest ?? query.query}><td><code className={styles.query} title={query.query}>{query.query}</code></td><td className={styles.numeric}>{number(query.executions)}</td><td className={styles.numeric}>{number(query.timing.average_ms)} ms</td><td className={styles.numeric}>{number(query.timing.max_ms)} ms</td><td className={styles.numeric}>{number(query.timing.total_ms)} ms</td><td>{query.digest && <button type='button' className={styles.actionButton} onClick={() => onQueryDetails(query.digest!)}>Detalhes</button>}</td></tr>)}</tbody></table></div> : <p className={styles.compactEmpty}>{queries.data?.message ?? 'Consultando digests relacionados…'}</p>}
      </div>
    </> : data && <p className={styles.compactEmpty}>{data.message}</p>}
  </section>;
}
