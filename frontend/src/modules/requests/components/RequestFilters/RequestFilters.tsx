import { RotateCcw } from 'lucide-react';
import type { RequestFilters as Filters } from '../../models/request.model';
import styles from './RequestFilters.module.css';

interface RequestFiltersProps {
  value: Filters;
  onChange: (value: Filters) => void;
  onReset: () => void;
  applications: readonly { id: string; name: string }[];
}
export function RequestFilters({
  value,
  onChange,
  onReset,
  applications,
}: RequestFiltersProps) {
  const update = (key: keyof Filters, field: string) =>
    onChange({ ...value, [key]: field });
  const methods = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'];
  const statuses = [200, 301, 400, 401, 403, 404, 429, 500, 502, 503, 504];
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
          value={value.applicationId}
          onChange={(event) => update('applicationId', event.target.value)}
        >
          <option value=''>Todos os sistemas</option>
          {applications.map((application) => (
            <option key={application.id} value={application.id}>
              {application.name}
            </option>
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
          value={value.path}
          onChange={(event) => update('path', event.target.value)}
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
