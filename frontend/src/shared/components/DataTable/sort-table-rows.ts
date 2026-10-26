import type { TableColumn } from './DataTable.types';

export function sortTableRows<T>(rows: readonly T[], column: TableColumn<T>, direction: 'asc' | 'desc'): T[] {
  const sign = direction === 'asc' ? 1 : -1;
  const valueFor = column.sortValue ?? ((row: T) => (row as Record<string, string | number | null | undefined>)[column.key]);
  return rows.map((row, index) => ({ row, index, value: valueFor(row) }))
    .sort((left, right) => {
      const leftMissing = left.value === null || left.value === undefined || left.value === '';
      const rightMissing = right.value === null || right.value === undefined || right.value === '';
      if (leftMissing || rightMissing) return leftMissing === rightMissing ? left.index - right.index : leftMissing ? 1 : -1;
      const leftDate = column.sortType === 'date' ? Date.parse(String(left.value)) : null;
      const rightDate = column.sortType === 'date' ? Date.parse(String(right.value)) : null;
      const leftInvalidDate = leftDate !== null && !Number.isFinite(leftDate);
      const rightInvalidDate = rightDate !== null && !Number.isFinite(rightDate);
      if (leftInvalidDate || rightInvalidDate) return leftInvalidDate === rightInvalidDate ? left.index - right.index : leftInvalidDate ? 1 : -1;
      let comparison: number;
      if (column.sortType === 'number' || (column.sortType === undefined && typeof left.value === 'number')) {
        comparison = Number(left.value) - Number(right.value);
      } else if (column.sortType === 'date') {
        comparison = leftDate! - rightDate!;
      } else {
        comparison = String(left.value).localeCompare(String(right.value), 'pt-BR', { numeric: true, sensitivity: 'base' });
      }
      return comparison === 0 ? left.index - right.index : comparison * sign;
    }).map(({ row }) => row);
}
