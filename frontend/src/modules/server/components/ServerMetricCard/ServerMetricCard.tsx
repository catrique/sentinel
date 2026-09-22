import type { ReactNode } from 'react';

import styles from './ServerMetricCard.module.css';

interface ServerMetricCardProps {
  label: string;
  value: string;
  detail: ReactNode;
  percent?: number;
}

export function ServerMetricCard({
  label,
  value,
  detail,
  percent,
}: ServerMetricCardProps) {
  return (
    <article className={styles.card} aria-label={label}>
      <h2>{label}</h2>
      <strong>{value}</strong>
      {percent !== undefined && (
        <meter min={0} max={100} value={percent} aria-label={`${label}: ${value}`} />
      )}
      <p>{detail}</p>
    </article>
  );
}
