import { Search, X } from 'lucide-react';
import { useId, type ReactNode } from 'react';
import type { AnalyticsFiltersState } from '../../models/request-analytics.model';
import type { RequestFilterOption } from '../../models/request-explorer.model';
import styles from './RequestAnalytics.module.css';

interface AnalyticsFiltersProps<F extends AnalyticsFiltersState> {
  value: F;
  onChange: (value: F) => void;
  onReset: () => void;
  activeCount: number;
  searchLabel: string;
  applications: readonly RequestFilterOption[];
  methods: readonly string[];
  children: ReactNode;
}

export function AnalyticsFilters<F extends AnalyticsFiltersState>({ value, onChange, onReset, activeCount, searchLabel, applications, methods, children }: AnalyticsFiltersProps<F>) {
  const searchId = useId();
  return (
    <div className={styles.filters} role='group' aria-label={searchLabel}>
      <div className={styles.search}>
        <label htmlFor={searchId}>{searchLabel}</label>
        <div><Search size={16} aria-hidden='true' />
          <input id={searchId} type='search' placeholder={`${searchLabel}...`} value={value.search}
            onChange={(event) => onChange({ ...value, search: event.target.value })} />
        </div>
      </div>
      <div className={styles.selects}>
        <label>Sistema<select value={value.applicationId} onChange={(event) => onChange({ ...value, applicationId: event.target.value })}>
          <option value=''>Todos os sistemas</option>
          {applications.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
        </select></label>
        <label>Método<select value={value.method} onChange={(event) => onChange({ ...value, method: event.target.value })}>
          <option value=''>Todos os métodos</option>
          {methods.map((method) => <option key={method} value={method}>{method}</option>)}
        </select></label>
        {children}
      </div>
      <div className={styles.actions}>
        <span>Filtros ({activeCount})</span>
        {activeCount > 0 && <button type='button' onClick={onReset}><X size={13} aria-hidden='true' /> Limpar filtros</button>}
      </div>
    </div>
  );
}
