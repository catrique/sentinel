import { formatPercentage } from '../../formatters/format-percentage';
import type { Metric } from '../../models/metric.model';
import { Sparkline } from '../Sparkline/Sparkline';
import styles from './MetricCard.module.css';

export function MetricCard({
  label,
  value,
  unit,
  description,
  progress,
  tone = 'info',
  trend,
}: Metric) {
  return (
    <article className={styles.card} aria-label={label}>
      <h2 className={styles.label}>{label}</h2>
      <p className={styles.value}>
        {value}
        <span>{unit}</span>
      </p>
      {progress !== undefined && (
        <meter
          className={`${styles.meter} ${styles[tone]}`}
          min={0}
          max={100}
          value={progress}
          aria-label={`${label}: ${progress}%`}
        />
      )}
      <p className={styles.description}>{description}</p>
      {trend && (
        <div className={styles.trend}>
          <dl>
            <div>
              <dt>Média 60s</dt>
              <dd>{formatPercentage(trend.average)}</dd>
            </div>
            <div>
              <dt>Pico 60s</dt>
              <dd>{formatPercentage(trend.peak)}</dd>
            </div>
          </dl>
          <Sparkline
            values={trend.values}
            label={`Tendência de ${label} nas amostras dos últimos 60 segundos`}
          />
        </div>
      )}
    </article>
  );
}
