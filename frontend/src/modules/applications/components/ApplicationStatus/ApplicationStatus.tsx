import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import type { ApplicationStatus as Status } from '../../models/application.model';
import styles from './ApplicationStatus.module.css';

const statuses = {
  online: { label: 'Online', tone: 'success' },
  degraded: { label: 'Degradado', tone: 'warning' },
  offline: { label: 'Offline', tone: 'danger' },
  partial: { label: 'Descoberta parcial', tone: 'warning' },
  unknown: { label: 'Aguardando dados', tone: 'neutral' },
  not_monitored: { label: 'Somente descoberta', tone: 'neutral' },
  unavailable: { label: 'Monitoramento indisponível', tone: 'neutral' },
} as const;
export function ApplicationStatus({ status }: { status: Status }) {
  const { label, tone } = statuses[status];
  return <span className={styles.status}><StatusBadge tone={tone}>{label}</StatusBadge></span>;
}
