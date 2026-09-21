import type { ReactNode } from 'react';
import type { StatusTone } from '../../models/metric.model';
import styles from './StatusBadge.module.css';

interface StatusBadgeProps {
  children: ReactNode;
  tone?: StatusTone;
  dot?: boolean;
}
export function StatusBadge({
  children,
  tone = 'neutral',
  dot = true,
}: StatusBadgeProps) {
  return (
    <span className={`${styles.badge} ${styles[tone]}`}>
      {dot && <span className={styles.dot} aria-hidden='true' />}
      {children}
    </span>
  );
}
