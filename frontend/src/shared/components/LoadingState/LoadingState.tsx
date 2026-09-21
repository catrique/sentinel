import { ShieldCheck } from 'lucide-react';
import styles from './LoadingState.module.css';

export function LoadingState({
  message = 'Validando sessão...',
}: {
  message?: string;
}) {
  return (
    <div className={styles.loading} role='status'>
      <ShieldCheck size={28} aria-hidden='true' />
      <p>{message}</p>
      <span>Conectando ao Sentinel</span>
    </div>
  );
}
