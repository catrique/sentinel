import type { ReactNode } from 'react';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';

export function DatabaseSortableHeader<T extends string>({
  field, current, direction, onSort, numeric, children,
}: {
  field: T;
  current: T;
  direction: 'asc' | 'desc';
  onSort: (field: T) => void;
  numeric?: boolean;
  children: ReactNode;
}) {
  const active = current === field;
  return (
    <th
      scope='col'
      aria-sort={active ? (direction === 'asc' ? 'ascending' : 'descending') : 'none'}
      className={numeric ? styles.numeric : undefined}
    >
      <button type='button' onClick={() => onSort(field)}>
        {children}{active ? (direction === 'asc' ? ' ↑' : ' ↓') : ''}
      </button>
    </th>
  );
}
