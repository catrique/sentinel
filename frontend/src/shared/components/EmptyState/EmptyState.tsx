import { SearchX } from 'lucide-react';
import type { ReactNode } from 'react';
import styles from './EmptyState.module.css';

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className={styles.empty}>
      <SearchX size={26} aria-hidden='true' />
      <h2>{title}</h2>
      <p>{description}</p>
      {action}
    </div>
  );
}
