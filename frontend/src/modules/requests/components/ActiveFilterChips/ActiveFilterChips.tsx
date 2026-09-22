import { X } from 'lucide-react';
import type { ActiveRequestFilter, RequestFiltersState } from '../../models/request-explorer.model';
import styles from './ActiveFilterChips.module.css';

export function ActiveFilterChips({ filters, onRemove }: {
  filters: readonly ActiveRequestFilter[];
  onRemove: (key: keyof RequestFiltersState) => void;
}) {
  return (
    <ul className={styles.chips} aria-label='Filtros ativos'>
      {filters.map((filter) => (
        <li key={filter.key}>
          <button type='button' onClick={() => onRemove(filter.key)} aria-label={'Remover filtro ' + filter.label} title={filter.label}>
            <span>{filter.label}</span><X size={12} aria-hidden='true' />
          </button>
        </li>
      ))}
    </ul>
  );
}
