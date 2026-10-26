import type { ReactNode } from 'react';

export interface TableColumn<T> {
  key: string;
  label: string;
  render: (row: T) => ReactNode;
  numeric?: boolean;
  sortValue?: (row: T) => string | number | null | undefined;
  sortType?: 'text' | 'number' | 'date';
}
export interface DataTableProps<T> {
  columns: readonly TableColumn<T>[];
  rows: readonly T[];
  rowKey: (row: T) => string;
  caption: string;
  sortable?: boolean;
  rowClassName?: string;
  onRowClick?: (row: T) => void;
}
