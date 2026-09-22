import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import styles from './RequestStatusBadge.module.css';

export function RequestStatusBadge({ status }: { status: number }) {
  const category = status >= 500 ? 'Erro do servidor' : status >= 400 ? 'Erro do cliente'
    : status >= 300 ? 'Redirecionamento' : status >= 200 ? 'Sucesso' : 'Informativo';
  const tone = status >= 500 ? 'danger' : status >= 400 ? 'warning'
    : status >= 300 ? 'info' : status >= 200 ? 'success' : 'neutral';
  return (
    <span className={styles.status} title={category}>
      <StatusBadge tone={tone} dot={false}>{status}<span className={styles.label}> · {category}</span></StatusBadge>
    </span>
  );
}
