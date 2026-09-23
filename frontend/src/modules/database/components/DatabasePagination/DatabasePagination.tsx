import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';

export function DatabasePagination({ page, pageSize, total, totalPages, onPage, onPageSize }: {
  page: number;
  pageSize: number;
  total: number;
  totalPages: number;
  onPage: (page: number) => void;
  onPageSize: (size: number) => void;
}) {
  return (
    <nav className={styles.pagination} aria-label='Paginação da tabela'>
      <span>{total} resultado{total === 1 ? '' : 's'}</span>
      <label>
        <span className={styles.updating}>Por página </span>
        <select aria-label='Resultados por página' value={pageSize} onChange={(event) => onPageSize(Number(event.target.value))}>
          {[25, 50, 100].map((size) => <option key={size} value={size}>{size}</option>)}
        </select>
      </label>
      <button type='button' disabled={page <= 1} onClick={() => onPage(page - 1)}>Anterior</button>
      <span>{page} / {Math.max(1, totalPages)}</span>
      <button type='button' disabled={!totalPages || page >= totalPages} onClick={() => onPage(page + 1)}>Próxima</button>
    </nav>
  );
}
