import { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';
import { EmptyState } from '../EmptyState/EmptyState';
import type { DataTableProps } from './DataTable.types';
import { sortTableRows } from './sort-table-rows';
import styles from './DataTable.module.css';

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  caption,
  sortable = false,
  rowClassName,
  onRowClick,
}: DataTableProps<T>) {
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [direction, setDirection] = useState<'asc' | 'desc'>('asc');
  const activeColumn = sortable ? columns.find((column) => column.key === sortKey) : undefined;
  const visibleRows = useMemo(() => activeColumn ? sortTableRows(rows, activeColumn, direction) : rows,
    [rows, activeColumn, direction]);
  if (!rows.length)
    return (
      <EmptyState
        title='Nenhum resultado'
        description='Ajuste os filtros ou aguarde a chegada de novos registros.'
      />
    );
  return (
    <div
      className={styles.scroll}
      role='region'
      aria-label={caption}
      tabIndex={0}
    >
      <table className={styles.table}>
        <caption>{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope='col'
                className={column.numeric ? styles.numeric : undefined}
                aria-sort={sortable ? sortKey === column.key ? direction === 'asc' ? 'ascending' : 'descending' : 'none' : undefined}
              >
                {sortable ? <button type='button' className={styles.sortButton} onClick={() => {
                  if (sortKey === column.key) setDirection((current) => current === 'asc' ? 'desc' : 'asc');
                  else { setSortKey(column.key); setDirection('asc'); }
                }} aria-label={`${column.label}, ordenar ${sortKey === column.key && direction === 'asc' ? 'decrescente' : 'crescente'}`}>
                  {column.label}{sortKey === column.key ? direction === 'asc' ? <ArrowUp size={12} aria-hidden='true' /> : <ArrowDown size={12} aria-hidden='true' /> : <ArrowUpDown size={12} aria-hidden='true' />}
                </button> : column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {visibleRows.map((row) => (
            <tr
              key={rowKey(row)}
              className={rowClassName}
              onClick={onRowClick ? (event) => {
                if ((event.target as HTMLElement).closest('a, button, input, select')) return;
                onRowClick(row);
              } : undefined}
              onKeyDown={onRowClick ? (event) => {
                if (event.key === 'Enter' && event.target === event.currentTarget) onRowClick(row);
              } : undefined}
              tabIndex={onRowClick ? 0 : undefined}
            >
              {columns.map((column) => (
                <td
                  key={column.key}
                  className={column.numeric ? styles.numeric : undefined}
                >
                  {column.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
