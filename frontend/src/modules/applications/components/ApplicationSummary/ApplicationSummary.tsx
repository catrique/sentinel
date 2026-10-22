import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import type { Application } from '../../models/application.model';
import styles from './ApplicationSummary.module.css';

export function ApplicationSummary({ applications }: { applications: readonly Application[] }) {
  const apps = applications.filter((app) => !['technical_pattern', 'static_pattern'].includes(app.type || ''));
  return <div className={styles.summary}>
    <strong>{apps.length} aplicações</strong>
    <StatusBadge tone='success'>{apps.filter((app) => (app.overall_status ?? app.status) === 'online').length} online</StatusBadge>
    <StatusBadge tone='warning'>{apps.filter((app) => (app.overall_status ?? app.status) === 'degraded').length} degradadas</StatusBadge>
    <StatusBadge tone='danger'>{apps.filter((app) => (app.overall_status ?? app.status) === 'offline').length} offline</StatusBadge>
    <StatusBadge tone='neutral'>{apps.filter((app) => app.http_telemetry_status !== 'active' && app.request_telemetry_status !== 'active').length} sem telemetria HTTP</StatusBadge>
    {applications.length > apps.length && <span className={styles.technical}>{applications.length - apps.length} padrões técnicos</span>}
  </div>;
}
