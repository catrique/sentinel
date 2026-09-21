import type { ReactNode } from 'react';
import styles from './SectionHeader.module.css';

interface SectionHeaderProps {
  title: string;
  description?: string;
  action?: ReactNode;
}
export function SectionHeader({
  title,
  description,
  action,
}: SectionHeaderProps) {
  return (
    <header className={styles.header}>
      <div>
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>
      {action && <div className={styles.action}>{action}</div>}
    </header>
  );
}
