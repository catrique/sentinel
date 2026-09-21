import type { Metric } from '../../models/metric.model';
import { MetricCard } from '../MetricCard/MetricCard';
import styles from './MetricGrid.module.css';

export function MetricGrid({ metrics }: { metrics: readonly Metric[] }) {
  return (
    <div className={styles.grid}>
      {metrics.map((metric) => (
        <MetricCard key={metric.label} {...metric} />
      ))}
    </div>
  );
}
