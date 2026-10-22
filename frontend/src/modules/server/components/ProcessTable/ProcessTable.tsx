import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatBytes } from '../../../../shared/formatters/format-bytes';
import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import type { ServerProcess } from '../../queries/get-top-processes/get-top-processes.model';
import styles from './ProcessTable.module.css';

const columns: TableColumn<ServerProcess>[] = [
  {
    key: 'pid',
    label: 'PID',
    numeric: true,
    render: (process) => process.pid,
  },
  {
    key: 'name',
    label: 'Processo',
    render: (process) => <strong>{process.name}</strong>,
  },
  {
    key: 'cpu',
    label: 'CPU',
    numeric: true,
    render: (process) => formatPercentage(process.cpu_percent),
  },
  {
    key: 'ram',
    label: 'RAM',
    numeric: true,
    render: (process) => formatPercentage(process.memory_percent),
  },
  {
    key: 'memory',
    label: 'Memória',
    numeric: true,
    render: (process) => formatBytes(process.memory_bytes),
  },
  {
    key: 'status',
    label: 'Status',
    render: (process) => (
      <StatusBadge tone={process.status === 'running' ? 'success' : 'neutral'}>
        {process.status}
      </StatusBadge>
    ),
  },
];

export function ProcessTable({
  processes,
  error,
}: {
  processes: ServerProcess[] | null;
  error: string | null;
}) {
  return (
    <section className={styles.panel} aria-labelledby='processes-title'>
      <header>
        <div>
          <h2 id='processes-title'>Processos</h2>
          <p>Maiores consumidores de CPU e memória</p>
        </div>
        <span>Atualização a cada 15 s</span>
      </header>
      {error && <p className={styles.error}>{error}</p>}
      {processes === null ? (
        <LoadingState message='Coletando processos...' />
      ) : (
        <DataTable
          columns={columns}
          rows={processes}
          rowKey={(process) => String(process.pid)}
          caption='Processos com maior consumo de recursos'
        />
      )}
    </section>
  );
}
