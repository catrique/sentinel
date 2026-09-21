import type { ReactNode } from 'react';
import { SectionHeader } from '../SectionHeader/SectionHeader';
import styles from './Panel.module.css';

interface PanelProps {
  title: string;
  description?: string;
  action?: ReactNode;
  children: ReactNode;
}
export function Panel({ title, description, action, children }: PanelProps) {
  return (
    <section className={styles.panel} aria-label={title}>
      <SectionHeader title={title} description={description} action={action} />
      {children}
    </section>
  );
}
