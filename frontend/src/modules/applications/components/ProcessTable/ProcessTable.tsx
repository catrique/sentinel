import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatPercent } from '../../../../shared/utils/format';
import { formatBytes, formatDuration } from '../../helpers/application-format';
import type { ApplicationProcess } from '../../models/application.model';
import styles from './ProcessTable.module.css';

const status = {
  online: { label: 'Online', tone: 'success' },
  offline: { label: 'Offline', tone: 'danger' },
  errored: { label: 'Com erro', tone: 'danger' },
  not_found: { label: 'Não encontrado', tone: 'warning' },
  unavailable: { label: 'Indisponível', tone: 'neutral' },
} as const;

const columns: TableColumn<ApplicationProcess>[] = [
  { key: 'name', label: 'Processo', render: (row) => row.name },
  { key: 'pid', label: 'PID', numeric: true, render: (row) => row.pid ?? '—' },
  {
    key: 'status',
    label: 'Status',
    render: (row) => (
      <StatusBadge tone={status[row.status].tone}>{status[row.status].label}</StatusBadge>
    ),
  },
  { key: 'cpu', label: 'CPU', numeric: true, render: (row) => formatPercent(row.cpu_percent) },
  { key: 'ram', label: 'RAM', numeric: true, render: (row) => formatBytes(row.memory_bytes) },
  { key: 'uptime', label: 'Uptime', render: (row) => formatDuration(row.uptime_seconds) },
  { key: 'restarts', label: 'Reinícios', numeric: true, render: (row) => row.restart_count },
];

export function ProcessTable({ processes }: { processes: readonly ApplicationProcess[] }) {
  return (
    <div className={styles.processes}>
      <DataTable
        columns={columns}
        rows={processes}
        rowKey={(row) => `${row.name}:${row.pid ?? row.status}`}
        caption='Processos configurados para o sistema'
      />
    </div>
  );
}
