import type { ReactNode } from 'react';
import styles from './PageContainer.module.css';

interface PageContainerProps {
  title: string;
  description: string;
  children: ReactNode;
  action?: ReactNode;
  footer?: {
    primary: string;
    secondary: string;
  };
}
export function PageContainer({
  title,
  description,
  children,
  action,
  footer = {
    primary: 'Métricas das fontes disponíveis no host',
    secondary: 'Sentinel 2.0',
  },
}: PageContainerProps) {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>SENTINEL / OBSERVABILIDADE</p>
          <h1>{title}</h1>
          <p className={styles.description}>{description}</p>
        </div>
        {action && <div className={styles.action}>{action}</div>}
      </header>
      <div className={styles.content}>{children}</div>
      <footer className={styles.footer}>
        <span>{footer.primary}</span>
        <span>{footer.secondary}</span>
      </footer>
    </div>
  );
}
