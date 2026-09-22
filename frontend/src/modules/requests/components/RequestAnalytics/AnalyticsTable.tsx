import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';
import { useEffect, useRef } from 'react';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import type { AnalyticsSort } from '../../models/request-analytics.model';
import styles from '../RequestTable/RequestTable.module.css';

interface AnalyticsTableProps<T, Field extends string> {
  columns: readonly (TableColumn<T> & { key: Field })[];
  rows: readonly T[];
  rowKey: (row: T) => string;
  caption: string;
  page: number;
  sort: AnalyticsSort<Field>;
  onSort: (field: Field) => void;
}

export function AnalyticsTable<T, Field extends string>({ columns, rows, rowKey, caption, page, sort, onSort }: AnalyticsTableProps<T, Field>) {
  const scrollRef = useRef<HTMLDivElement>(null);
  useEffect(() => { if (scrollRef.current) scrollRef.current.scrollTop = 0; }, [page, sort]);
  return (
    <div ref={scrollRef} className={styles.scroll} role='region' aria-label={caption} tabIndex={0}>
      <table className={styles.table}>
        <caption>{caption}. Ative os cabeçalhos para alternar a ordenação.</caption>
        <thead><tr>{columns.map((column) => {
          const active = sort.field === column.key;
          const ascending = active && sort.direction === 'asc';
          const Icon = active ? (ascending ? ArrowUp : ArrowDown) : ArrowUpDown;
          return <th key={column.key} scope='col' className={column.numeric ? styles.numeric : undefined}
            aria-sort={active ? (ascending ? 'ascending' : 'descending') : 'none'}>
            <button type='button' onClick={() => onSort(column.key)}
              aria-label={`Ordenar por ${column.label} em ordem ${ascending ? 'decrescente' : 'crescente'}`}>
              {column.label}<Icon size={13} aria-hidden='true' />
            </button>
          </th>;
        })}</tr></thead>
        <tbody>{rows.map((row) => <tr key={rowKey(row)}>{columns.map((column) =>
          <td key={column.key} className={column.numeric ? styles.numeric : undefined}>{column.render(row)}</td>,
        )}</tr>)}</tbody>
      </table>
    </div>
  );
}
