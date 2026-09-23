import type { DatabaseTables } from '../../queries/get-database-tables/get-database-tables.model';
import type { DatabaseTableParameters } from '../../queries/get-database-tables/get-database-tables.query';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';
import { DatabasePagination } from '../DatabasePagination/DatabasePagination';
import { DatabaseTableTable, type DatabaseTableSort } from '../DatabaseTableTable/DatabaseTableTable';

export function DatabaseTablesExplorer({ data, updating, parameters, schemas, onChange, onSelect }: {
  data: DatabaseTables;
  updating: boolean;
  parameters: DatabaseTableParameters;
  schemas: readonly string[];
  onChange: (parameters: DatabaseTableParameters) => void;
  onSelect: (schema: string, table: string) => void;
}) {
  const update = (changes: Partial<DatabaseTableParameters>) => onChange({ ...parameters, ...changes, page: changes.page ?? 1 });
  const sort = parameters.sort ?? 'total_bytes';
  const direction = parameters.direction ?? 'desc';
  const onSort = (field: DatabaseTableSort) => update({ sort: field, direction: sort === field && direction === 'desc' ? 'asc' : 'desc' });
  return <>
    <div className={styles.filters}>
      <label className={styles.field}>Banco<select value={parameters.schema ?? ''} onChange={(event) => update({ schema: event.target.value })}><option value=''>Todos</option>{schemas.map((schema) => <option key={schema}>{schema}</option>)}</select></label>
      <label className={styles.field}>Busca por tabela<input value={parameters.search ?? ''} onChange={(event) => update({ search: event.target.value })} /></label>
      <label className={styles.field}>Engine<input value={parameters.engine ?? ''} onChange={(event) => update({ engine: event.target.value })} /></label>
      <label className={styles.field}>Tamanho mínimo<select value={parameters.minimumBytes ?? 0} onChange={(event) => update({ minimumBytes: Number(event.target.value) || undefined })}>
        <option value={0}>Todos</option><option value={10 * 1024 ** 2}>&gt; 10 MB</option><option value={100 * 1024 ** 2}>&gt; 100 MB</option><option value={500 * 1024 ** 2}>&gt; 500 MB</option><option value={1024 ** 3}>&gt; 1 GB</option>
      </select></label>
      {updating && <span className={styles.updating}>Atualizando…</span>}
    </div>
    {data.items.length ? <DatabaseTableTable tables={data.items} sort={sort} direction={direction} onSort={onSort} onSelect={onSelect} /> : <p className={styles.compactEmpty}>Nenhuma tabela corresponde aos filtros.</p>}
    <DatabasePagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPage={(page) => update({ page })} onPageSize={(pageSize) => update({ pageSize })} />
  </>;
}
