import { RotateCcw } from 'lucide-react';
import type {
  RequestFilters as Filters,
  RequestRecord,
} from '../../models/request.model';
import styles from './RequestFilters.module.css';

interface RequestFiltersProps {
  value: Filters;
  onChange: (value: Filters) => void;
  onReset: () => void;
  records: readonly RequestRecord[];
}
export function RequestFilters({
  value,
  onChange,
  onReset,
  records,
}: RequestFiltersProps) {
  const update = (key: keyof Filters, field: string) =>
    onChange({ ...value, [key]: field });
  const applications = [...new Set(records.map((row) => row.application))];
  const methods = [...new Set(records.map((row) => row.method))];
  const statuses = [...new Set(records.map((row) => row.status))].sort();
  return (
    <form
      className={styles.filters}
      aria-label='Filtros de requisições'
      onSubmit={(event) => event.preventDefault()}
    >
      <div>
        <label htmlFor='request-application'>Sistema</label>
        <select
          id='request-application'
          value={value.application}
          onChange={(event) => update('application', event.target.value)}
        >
          <option value=''>Todos os sistemas</option>
          {applications.map((app) => (
            <option key={app}>{app}</option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor='request-method'>Método</label>
        <select
          id='request-method'
          value={value.method}
          onChange={(event) => update('method', event.target.value)}
        >
          <option value=''>Todos</option>
          {methods.map((method) => (
            <option key={method}>{method}</option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor='request-status'>Status</label>
        <select
          id='request-status'
          value={value.status}
          onChange={(event) => update('status', event.target.value)}
        >
          <option value=''>Todos</option>
          {statuses.map((status) => (
            <option key={status}>{status}</option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor='request-endpoint'>Endpoint</label>
        <input
          id='request-endpoint'
          value={value.endpoint}
          onChange={(event) => update('endpoint', event.target.value)}
          placeholder='Buscar rota...'
        />
      </div>
      <div>
        <label htmlFor='request-ip'>IP</label>
        <input
          id='request-ip'
          value={value.ip}
          onChange={(event) => update('ip', event.target.value)}
          placeholder='Buscar endereço...'
        />
      </div>
      <div>
        <label htmlFor='request-period'>Período</label>
        <select
          id='request-period'
          value={value.period}
          onChange={(event) => update('period', event.target.value)}
        >
          <option value='1440'>Últimas 24 horas</option>
          <option value='60'>Última hora</option>
          <option value='1'>Último minuto</option>
        </select>
      </div>
      <button
        type='button'
        onClick={onReset}
        aria-label='Limpar filtros'
        title='Limpar filtros'
      >
        <RotateCcw size={15} />
      </button>
    </form>
  );
}
