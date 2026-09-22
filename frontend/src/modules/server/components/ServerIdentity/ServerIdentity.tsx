import { Server } from 'lucide-react';

import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatUptime } from '../../../../shared/formatters/format-uptime';
import type { ServerOverview } from '../../queries/get-server-overview/get-server-overview.model';
import styles from './ServerIdentity.module.css';

export function ServerIdentity({ overview }: { overview: ServerOverview }) {
  return (
    <section className={styles.identity} aria-label='Identidade do servidor'>
      <span className={styles.icon}>
        <Server size={23} aria-hidden='true' />
      </span>
      <div className={styles.primary}>
        <h2>{overview.hostname}</h2>
        <p>
          {overview.platform} {overview.platform_release}
          <span>·</span>
          {overview.architecture}
        </p>
      </div>
      <dl>
        <div>
          <dt>Uptime</dt>
          <dd>{formatUptime(overview.uptime_seconds)}</dd>
        </div>
        <div>
          <dt>Inicializado em</dt>
          <dd>{formatDateTime(overview.boot_time)}</dd>
        </div>
      </dl>
    </section>
  );
}
