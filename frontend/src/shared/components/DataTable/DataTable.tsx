import { EmptyState } from '../EmptyState/EmptyState';
import type { DataTableProps } from './DataTable.types';
import styles from './DataTable.module.css';

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  caption,
}: DataTableProps<T>) {
  if (!rows.length)
    return (
      <EmptyState
        title='Nenhum resultado'
        description='Ajuste os filtros para encontrar registros nesta demonstração.'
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
              >
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)}>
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
