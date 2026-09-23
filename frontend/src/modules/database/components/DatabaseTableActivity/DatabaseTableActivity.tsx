import { formatNumber } from '../../../../shared/utils/format';
import type { DatabaseTableActivity as Activity, DatabaseTableActivityParameters } from '../../queries/get-database-table-activity/get-database-table-activity.model';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';
import { DatabasePagination } from '../DatabasePagination/DatabasePagination';
import { DatabaseSortableHeader } from '../DatabaseSortableHeader/DatabaseSortableHeader';

const number = (value: number | null) => value === null ? '—' : formatNumber(value);

type Sort = NonNullable<DatabaseTableActivityParameters['sort']>;

export function DatabaseTableActivity({ data, updating, parameters, schemas, onChange }: {
  data: Activity;
  updating: boolean;
  parameters: DatabaseTableActivityParameters;
  schemas: readonly string[];
  onChange: (parameters: DatabaseTableActivityParameters) => void;
}) {
  const update = (changes: Partial<DatabaseTableActivityParameters>) => onChange({ ...parameters, ...changes, page: changes.page ?? 1 });
  const sort = parameters.sort ?? 'operations';
  const direction = parameters.direction ?? 'desc';
  const onSort = (field: Sort) => update({ sort: field, direction: sort === field && direction === 'desc' ? 'asc' : 'desc' });
  return <>
    <div className={styles.filters}>
      <label className={styles.field}>Banco<select value={parameters.schema ?? ''} onChange={(event) => update({ schema: event.target.value })}><option value=''>Todos</option>{schemas.map((schema) => <option key={schema}>{schema}</option>)}</select></label>
      <label className={styles.field}>Busca por tabela<input value={parameters.search ?? ''} onChange={(event) => update({ search: event.target.value })} /></label>
      {updating && <span className={styles.updating}>Atualizando…</span>}
    </div>
    {data.items.length ? <div className={styles.scroll} role='region' aria-label='Atividade por tabela' tabIndex={0}>
      <table className={styles.table}><caption>Contadores acumulados do Performance Schema</caption><thead><tr>
        <DatabaseSortableHeader field='schema' current={sort} direction={direction} onSort={onSort}>Banco</DatabaseSortableHeader>
        <DatabaseSortableHeader field='table' current={sort} direction={direction} onSort={onSort}>Tabela</DatabaseSortableHeader>
        <DatabaseSortableHeader field='operations' current={sort} direction={direction} onSort={onSort} numeric>Operações</DatabaseSortableHeader>
        <DatabaseSortableHeader field='reads' current={sort} direction={direction} onSort={onSort} numeric>Leituras</DatabaseSortableHeader>
        <DatabaseSortableHeader field='writes' current={sort} direction={direction} onSort={onSort} numeric>Escritas</DatabaseSortableHeader>
        <DatabaseSortableHeader field='inserts' current={sort} direction={direction} onSort={onSort} numeric>INSERTs</DatabaseSortableHeader>
        <DatabaseSortableHeader field='updates' current={sort} direction={direction} onSort={onSort} numeric>UPDATEs</DatabaseSortableHeader>
        <DatabaseSortableHeader field='deletes' current={sort} direction={direction} onSort={onSort} numeric>DELETEs</DatabaseSortableHeader>
        <DatabaseSortableHeader field='total_wait_ms' current={sort} direction={direction} onSort={onSort} numeric>Tempo acumulado</DatabaseSortableHeader>
      </tr></thead><tbody>{data.items.map((row) => <tr key={`${row.schema}.${row.table}`}>
        <td>{row.schema}</td><td><code className={styles.name}>{row.table}</code></td>
        <td className={styles.numeric}>{number(row.operations)}</td><td className={styles.numeric}>{number(row.reads)}</td>
        <td className={styles.numeric}>{number(row.writes)}</td><td className={styles.numeric}>{number(row.inserts)}</td>
        <td className={styles.numeric}>{number(row.updates)}</td><td className={styles.numeric}>{number(row.deletes)}</td>
        <td className={styles.numeric}>{row.total_wait_ms === null ? '—' : `${number(row.total_wait_ms)} ms`}</td>
      </tr>)}</tbody></table>
    </div> : <p className={styles.compactEmpty}>Nenhuma atividade de tabela registrada.</p>}
    <DatabasePagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPage={(page) => update({ page })} onPageSize={(pageSize) => update({ pageSize })} />
  </>;
}
