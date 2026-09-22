import { AlertCircle, ChevronDown, RotateCcw, Search, SlidersHorizontal, Timer } from 'lucide-react';
import { useId, useState } from 'react';
import { REQUEST_LATENCY_OPTIONS, REQUEST_STATUS_OPTIONS, SLOW_REQUEST_THRESHOLD_MS } from '../../helpers/filter-requests';
import type { ActiveRequestFilter, RequestFilterOption, RequestFiltersState, RequestLatencyRange, RequestStatusFilter } from '../../models/request-explorer.model';
import { ActiveFilterChips } from '../ActiveFilterChips/ActiveFilterChips';
import styles from './RequestFilters.module.css';

interface RequestFiltersProps {
  value: RequestFiltersState;
  onChange: (value: RequestFiltersState) => void;
  onReset: () => void;
  onRemove: (key: keyof RequestFiltersState) => void;
  activeFilters: readonly ActiveRequestFilter[];
  applications: readonly RequestFilterOption[];
  methods: readonly string[];
  statusCodes: readonly number[];
}

export function RequestFilters({ value, onChange, onReset, onRemove, activeFilters, applications, methods, statusCodes }: RequestFiltersProps) {
  const id = useId();
  const [expanded, setExpanded] = useState(false);
  const update = <K extends keyof RequestFiltersState>(key: K, field: RequestFiltersState[K]) =>
    onChange({ ...value, [key]: field });
  const codes = [...new Set([...statusCodes, ...(/^\d+$/.test(value.status) ? [Number(value.status)] : [])])].sort((a, b) => a - b);

  return (
    <form className={styles.filters} aria-label='Filtros de requisições' onSubmit={(event) => event.preventDefault()}>
      <div className={styles.toolbar}>
        <div className={styles.search}>
          <label htmlFor={id + '-search'}>Buscar requisições</label>
          <div className={styles.searchInput}>
            <Search size={16} aria-hidden='true' />
            <input id={id + '-search'} type='search' value={value.search}
              onChange={(event) => update('search', event.target.value)}
              placeholder='Buscar requisições...' aria-describedby={id + '-search-hint'} />
          </div>
          <span id={id + '-search-hint'} className={styles.hint}>Endpoint, IP, sistema, método ou código HTTP</span>
        </div>
        <div className={styles.actions}>
          <button type='button' className={styles.expand} aria-expanded={expanded} aria-controls={id + '-details'}
            onClick={() => setExpanded((current) => !current)}>
            <SlidersHorizontal size={15} aria-hidden='true' />
            Filtros{activeFilters.length > 0 && <span className={styles.count}>{activeFilters.length}</span>}
            <ChevronDown size={14} aria-hidden='true' className={expanded ? styles.rotated : undefined} />
          </button>
          <button type='button' aria-pressed={value.status === 'errors'}
            onClick={() => update('status', value.status === 'errors' ? '' : 'errors')}>
            <AlertCircle size={14} aria-hidden='true' /> Somente erros
          </button>
          <button type='button' aria-pressed={value.latencyRange === 'slow'}
            onClick={() => update('latencyRange', value.latencyRange === 'slow' ? '' : 'slow')}
            title={'Latência ≥ ' + SLOW_REQUEST_THRESHOLD_MS + ' ms'}>
            <Timer size={14} aria-hidden='true' /> Lentas <span className={styles.threshold}>≥ {SLOW_REQUEST_THRESHOLD_MS} ms</span>
          </button>
        </div>
      </div>
      <div id={id + '-details'} className={styles.details} hidden={!expanded}>
        <label>Sistema
          <select value={value.applicationId} onChange={(event) => update('applicationId', event.target.value)}>
            <option value=''>Todos os sistemas</option>
            {applications.map((application) => <option key={application.value} value={application.value}>{application.label}</option>)}
          </select>
        </label>
        <label>Método
          <select value={value.method} onChange={(event) => update('method', event.target.value)}>
            <option value=''>Todos os métodos</option>
            {methods.map((method) => <option key={method} value={method}>{method}</option>)}
          </select>
        </label>
        <label>Status HTTP
          <select value={value.status} onChange={(event) => update('status', event.target.value as RequestStatusFilter)}>
            {REQUEST_STATUS_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            <optgroup label='Códigos específicos'>
              {codes.map((code) => <option key={code} value={code}>{code}</option>)}
            </optgroup>
          </select>
        </label>
        <label>Latência
          <select value={value.latencyRange} onChange={(event) => update('latencyRange', event.target.value as RequestLatencyRange)}>
            {REQUEST_LATENCY_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
        </label>
        <label>IP
          <input value={value.ip} onChange={(event) => update('ip', event.target.value)} placeholder='IPv4 ou IPv6, completo ou parcial' spellCheck={false} />
        </label>
        <label className={styles.endpoint}>Endpoint
          <input value={value.endpoint} onChange={(event) => update('endpoint', event.target.value)} placeholder='Parte do caminho, sem query string' spellCheck={false} />
        </label>
      </div>
      {activeFilters.length > 0 && (
        <div className={styles.active}>
          <ActiveFilterChips filters={activeFilters} onRemove={onRemove} />
          <button type='button' className={styles.reset} onClick={onReset}>
            <RotateCcw size={13} aria-hidden='true' /> Limpar filtros
          </button>
        </div>
      )}
    </form>
  );
}
