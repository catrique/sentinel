import { Clock3 } from 'lucide-react';
import type { ReactNode } from 'react';
import styles from './PageContainer.module.css';

interface PageContainerProps {
  title: string;
  description: string;
  children: ReactNode;
  action?: ReactNode;
}
export function PageContainer({
  title,
  description,
  children,
  action,
}: PageContainerProps) {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>SENTINEL / OBSERVABILIDADE</p>
          <h1>{title}</h1>
          <p className={styles.description}>{description}</p>
        </div>
        <div className={styles.action}>
          {action ?? (
            <span className={styles.period}>
              <Clock3 size={14} /> Últimas 24 horas
            </span>
          )}
        </div>
      </header>
      <div className={styles.content}>{children}</div>
      <footer className={styles.footer}>
        <span>Dados demonstrativos · coletores ainda não conectados</span>
        <span>Sentinel / Prévia visual</span>
      </footer>
    </div>
  );
}
