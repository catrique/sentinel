import type { Metric } from '../../models/metric.model';
import styles from './MetricCard.module.css';

export function MetricCard({
  label,
  value,
  unit,
  description,
  progress,
  tone = 'info',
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
    </article>
  );
}
