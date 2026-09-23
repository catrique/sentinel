import { formatNumber } from '../../../../shared/utils/format';
import type { DatabaseQueryDigestParameters, DatabaseQueryDigests } from '../../queries/get-database-query-digests/get-database-query-digests.model';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';
import { DatabasePagination } from '../DatabasePagination/DatabasePagination';
import { DatabaseQueryPresetBar } from '../DatabaseQueryPresetBar/DatabaseQueryPresetBar';
import { DatabaseSortableHeader } from '../DatabaseSortableHeader/DatabaseSortableHeader';

type Sort = NonNullable<DatabaseQueryDigestParameters['sort']>;
const number = (value: number | null) => value === null ? '—' : formatNumber(value);
const milliseconds = (value: number | null) => value === null ? '—' : `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 }).format(value)} ms`;
const date = (value: string | null) => value ? new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'medium' }).format(new Date(value)) : '—';

export function DatabaseQueryExplorer({ data, updating, parameters, schemas, onChange }: {
  data: DatabaseQueryDigests;
  updating: boolean;
  parameters: DatabaseQueryDigestParameters;
  schemas: readonly string[];
  onChange: (parameters: DatabaseQueryDigestParameters) => void;
}) {
  const update = (changes: Partial<DatabaseQueryDigestParameters>) => onChange({ ...parameters, ...changes, page: changes.page ?? 1 });
  const sort = parameters.sort ?? 'total_ms';
  const direction = parameters.direction ?? 'desc';
  const onSort = (field: Sort) => update({ sort: field, direction: sort === field && direction === 'desc' ? 'asc' : 'desc' });
  return <>
    <DatabaseQueryPresetBar current={sort} onSelect={(field) => update({ sort: field, direction: 'desc' })} />
    <div className={styles.filters}>
      <label className={styles.field}>Busca na query normalizada<input value={parameters.search ?? ''} onChange={(event) => update({ search: event.target.value })} /></label>
      <label className={styles.field}>Banco<select value={parameters.schema ?? ''} onChange={(event) => update({ schema: event.target.value })}><option value=''>Todos</option>{schemas.map((schema) => <option key={schema}>{schema}</option>)}</select></label>
      <label className={styles.check}><input type='checkbox' checked={parameters.errorsOnly ?? false} onChange={(event) => update({ errorsOnly: event.target.checked })} />Somente com erro</label>
      {updating && <span className={styles.updating}>Atualizando…</span>}
    </div>
    {data.items.length ? <div className={styles.scroll} role='region' aria-label='Análise de queries' tabIndex={0}>
      <table className={styles.table}><caption>Digests normalizados do Performance Schema</caption><thead><tr>
        <th scope='col'>Banco</th><th scope='col'>Query normalizada</th>
        <DatabaseSortableHeader field='executions' current={sort} direction={direction} onSort={onSort} numeric>Execuções</DatabaseSortableHeader>
        <DatabaseSortableHeader field='average_ms' current={sort} direction={direction} onSort={onSort} numeric>Média</DatabaseSortableHeader>
        <DatabaseSortableHeader field='max_ms' current={sort} direction={direction} onSort={onSort} numeric>Máx.</DatabaseSortableHeader>
        <DatabaseSortableHeader field='total_ms' current={sort} direction={direction} onSort={onSort} numeric>Tempo total</DatabaseSortableHeader>
        <DatabaseSortableHeader field='rows_examined' current={sort} direction={direction} onSort={onSort} numeric>Linhas examinadas</DatabaseSortableHeader>
        <DatabaseSortableHeader field='rows_sent' current={sort} direction={direction} onSort={onSort} numeric>Retornadas</DatabaseSortableHeader>
        <DatabaseSortableHeader field='errors' current={sort} direction={direction} onSort={onSort} numeric>Erros</DatabaseSortableHeader>
        <DatabaseSortableHeader field='last_seen' current={sort} direction={direction} onSort={onSort}>Última execução</DatabaseSortableHeader>
      </tr></thead><tbody>{data.items.map((row, index) => <tr key={row.digest ?? `${row.schema}-${index}`}>
        <td>{row.schema ?? '—'}</td><td><code className={styles.query} title={row.query}>{row.query}</code></td>
        <td className={styles.numeric}>{formatNumber(row.executions)}</td>
        <td className={styles.numeric}>{milliseconds(row.timing.average_ms)}</td>
        <td className={styles.numeric}>{milliseconds(row.timing.max_ms)}</td>
        <td className={styles.numeric}>{milliseconds(row.timing.total_ms)}</td>
        <td className={styles.numeric}>{number(row.rows.examined)}</td>
        <td className={styles.numeric}>{number(row.rows.sent)}</td>
        <td className={styles.numeric}>{number(row.errors)}</td><td>{date(row.last_seen)}</td>
      </tr>)}</tbody></table>
    </div> : <p className={styles.compactEmpty}>Nenhum digest corresponde aos filtros.</p>}
    <DatabasePagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPage={(page) => update({ page })} onPageSize={(pageSize) => update({ pageSize })} />
  </>;
}
