import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { formatNumber } from '../../../../shared/utils/format';
import type { RequestsOverview } from '../../queries/get-requests-overview/get-requests-overview.model';
import styles from './StatusDistribution.module.css';

const relevantCodes = [200, 301, 400, 401, 403, 404, 429, 500, 502, 503, 504];

export function StatusDistribution({
  overview,
}: {
  overview: RequestsOverview;
}) {
  return (
    <section className={styles.panel} aria-labelledby='status-distribution-title'>
      <header>
        <h2 id='status-distribution-title'>Status HTTP</h2>
        <p>Distribuição das respostas observadas hoje</p>
      </header>
      <dl className={styles.groups}>
        {Object.entries(overview.status_groups).map(([group, count]) => (
          <div key={group} className={styles[`group${group[0]}`]}>
            <dt>{group}</dt>
            <dd>{formatNumber(count)}</dd>
          </div>
        ))}
      </dl>
      <div className={styles.codes}>
        {relevantCodes
          .filter((status) => (overview.status_codes[String(status)] ?? 0) > 0)
          .map((status) => (
            <div key={status}>
              <HttpStatusBadge status={status} />
              <strong>{formatNumber(overview.status_codes[String(status)])}</strong>
            </div>
          ))}
      </div>
    </section>
  );
}
