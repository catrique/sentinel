import { ChevronLeft, ChevronRight } from 'lucide-react';
import { formatNumber } from '../../../../shared/utils/format';
import { REQUEST_PAGE_SIZES, type RequestPageSize } from '../../models/request-explorer.model';
import styles from './RequestPagination.module.css';

interface RequestPaginationProps {
  page: number;
  pageCount: number;
  pageSize: RequestPageSize;
  total: number;
  itemLabel?: string;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: RequestPageSize) => void;
}

export function RequestPagination({ page, pageCount, pageSize, total, itemLabel = '', onPageChange, onPageSizeChange }: RequestPaginationProps) {
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);
  return (
    <div className={styles.pagination}>
      <span role='status'>{formatNumber(start)}–{formatNumber(end)} de {formatNumber(total)}{itemLabel && ` ${itemLabel}`}</span>
      <label>Por página
        <select value={pageSize} onChange={(event) => onPageSizeChange(Number(event.target.value) as RequestPageSize)}>
          {REQUEST_PAGE_SIZES.map((size) => <option key={size} value={size}>{size}</option>)}
        </select>
      </label>
      <nav aria-label={`Paginação de ${itemLabel || 'requisições'}`}>
        <button type='button' disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
          <ChevronLeft size={14} aria-hidden='true' /> Anterior
        </button>
        <span className={styles.page}>Página {page} de {pageCount}</span>
        <button type='button' disabled={page >= pageCount} onClick={() => onPageChange(page + 1)}>
          Próxima <ChevronRight size={14} aria-hidden='true' />
        </button>
      </nav>
    </div>
  );
}
