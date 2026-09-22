import { Clock3 } from 'lucide-react';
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
    primary: 'Dados demonstrativos · coletores ainda não conectados',
    secondary: 'Sentinel / Prévia visual',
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
        <span>{footer.primary}</span>
        <span>{footer.secondary}</span>
      </footer>
    </div>
  );
}
