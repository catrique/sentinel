import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import type { Application } from '../../models/application.model';
import styles from './ApplicationSummary.module.css';

export function ApplicationSummary({ applications }: { applications: readonly Application[] }) {
  const apps = applications.filter((app) => app.type === 'application');
  const count = (status: string) => apps.filter((app) => app.runtime_status === status).length;
  const unverifiable = apps.filter((app) => !['online', 'offline', 'degraded'].includes(app.runtime_status)).length;
  const httpObserved = apps.filter((app) => (app.http_telemetry_status ?? app.request_telemetry_status) === 'active').length;
  return <div className={styles.summary} aria-label='Resumo das aplicações identificadas'>
    <strong>{apps.length} aplicações</strong>
    <StatusBadge tone='danger'>{count('offline')} offline</StatusBadge>
    <StatusBadge tone='warning'>{count('degraded')} degradadas</StatusBadge>
    <StatusBadge tone='success'>{count('online')} online</StatusBadge>
    <StatusBadge tone='neutral'>{unverifiable} não verificáveis</StatusBadge>
    <span className={styles.coverage}>HTTP: {httpObserved}/{apps.length} monitoradas</span>
  </div>;
}
