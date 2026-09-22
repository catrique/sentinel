import type { Application } from '../../models/application.model';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import styles from './ApplicationSummary.module.css';

export function ApplicationSummary({
  applications,
}: {
  applications: readonly Application[];
}) {
  return (
    <div className={styles.summary}>
      <strong>{applications.length} sistemas</strong>
      <StatusBadge tone='success'>
        {applications.filter((app) => app.status === 'online').length} online
      </StatusBadge>
      <StatusBadge tone='warning'>
        {applications.filter((app) => app.status === 'degraded').length}{' '}
        degradado
      </StatusBadge>
      <StatusBadge tone='neutral'>
        {applications.filter((app) => app.status === 'offline').length} offline
      </StatusBadge>
      <StatusBadge tone='neutral'>
        {
          applications.filter((app) =>
            ['not_monitored', 'unavailable'].includes(app.status),
          ).length
        }{' '}
        não monitorado
      </StatusBadge>
    </div>
  );
}
