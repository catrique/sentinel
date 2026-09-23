import { formatNumber } from '../../../../shared/utils/format';
import type { DatabaseProcesses } from '../../queries/get-database-processes/get-database-processes.model';
import type { DatabaseProcessParameters } from '../../queries/get-database-processes/get-database-processes.query';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';
import { DatabasePagination } from '../DatabasePagination/DatabasePagination';
import { DatabaseSortableHeader } from '../DatabaseSortableHeader/DatabaseSortableHeader';

type Sort = NonNullable<DatabaseProcessParameters['sort']>;

export function DatabaseConnectionsExplorer({ data, updating, parameters, onChange, queriesOnly = false }: {
  data: DatabaseProcesses;
  updating: boolean;
  parameters: DatabaseProcessParameters;
  onChange: (parameters: DatabaseProcessParameters) => void;
  queriesOnly?: boolean;
}) {
  const update = (changes: Partial<DatabaseProcessParameters>) => onChange({
    ...parameters,
    ...changes,
    page: changes.page ?? 1,
  });
  const sort = parameters.sort ?? 'running_seconds';
  const direction = parameters.direction ?? 'desc';
  const onSort = (field: Sort) => update({ sort: field, direction: sort === field && direction === 'desc' ? 'asc' : 'desc' });
  return <>
    {!queriesOnly && <div className={styles.cards}>
      {[
        ['Total', formatNumber(data.summary.total)], ['Executando', formatNumber(data.summary.executing)],
        ['Sleep', formatNumber(data.summary.sleep)], ['Daemons', formatNumber(data.summary.daemon)],
        ['Outras', formatNumber(data.summary.other)],
        ['Maior execução', data.summary.longest_running_seconds === null ? '—' : `${data.summary.longest_running_seconds}s`],
      ].map(([label, value]) => <div className={styles.card} key={label}><span>{label}</span><strong>{value}</strong></div>)}
    </div>}
    <div className={styles.filters}>
      {[
        ['Busca', 'search'], ['Usuário', 'user'], ['Banco', 'schema'],
        ['Command', 'command'], ['Estado', 'state'],
      ].map(([label, key]) => <label className={styles.field} key={key}>{label}<input value={String(parameters[key as keyof DatabaseProcessParameters] ?? '')} onChange={(event) => update({ [key]: event.target.value } as Partial<DatabaseProcessParameters>)} /></label>)}
      <label className={styles.check}><input type='checkbox' checked={parameters.onlyRunning ?? false} onChange={(event) => update({ onlyRunning: event.target.checked })} />Somente executando</label>
      {updating && <span className={styles.updating}>Atualizando…</span>}
    </div>
    {data.items.length ? <div className={styles.scroll} role='region' aria-label='Conexões abertas' tabIndex={0}>
      <table className={styles.table}><caption>Conexões abertas no MySQL</caption><thead><tr>
        <DatabaseSortableHeader field='id' current={sort} direction={direction} onSort={onSort} numeric>ID</DatabaseSortableHeader>
        <DatabaseSortableHeader field='user' current={sort} direction={direction} onSort={onSort}>Usuário</DatabaseSortableHeader>
        <DatabaseSortableHeader field='host' current={sort} direction={direction} onSort={onSort}>Host/IP</DatabaseSortableHeader>
        <DatabaseSortableHeader field='database' current={sort} direction={direction} onSort={onSort}>Banco</DatabaseSortableHeader>
        <DatabaseSortableHeader field='command' current={sort} direction={direction} onSort={onSort}>Command</DatabaseSortableHeader>
        <DatabaseSortableHeader field='running_seconds' current={sort} direction={direction} onSort={onSort} numeric>Tempo</DatabaseSortableHeader>
        <DatabaseSortableHeader field='state' current={sort} direction={direction} onSort={onSort}>State</DatabaseSortableHeader>
        <th scope='col'>Tipo</th><th scope='col'>Query preview</th>
      </tr></thead><tbody>{data.items.map((row) => <tr key={row.id}>
        <td className={styles.numeric}>{row.id}</td><td>{row.user}</td><td>{row.host || '—'}</td>
        <td>{row.database ?? '—'}</td><td>{row.command}</td>
        <td className={styles.numeric}>{row.running_seconds === null ? '—' : `${row.running_seconds}s`}</td>
        <td>{row.state ?? '—'}</td><td><span className={styles.badge}>{row.category}</span></td>
        <td><code className={styles.query} title={row.query_preview ?? undefined}>{row.query_preview ?? '—'}</code></td>
      </tr>)}</tbody></table>
    </div> : <p className={styles.compactEmpty}>Nenhuma conexão corresponde aos filtros.</p>}
    <DatabasePagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPage={(page) => update({ page })} onPageSize={(pageSize) => update({ pageSize })} />
  </>;
}
