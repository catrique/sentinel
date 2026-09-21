import { StatusBadge } from '../StatusBadge/StatusBadge';
import styles from './HttpStatusBadge.module.css';

const statusLabels: Record<number, string> = {
  200: 'OK',
  301: 'Redirecionado',
  400: 'Requisição inválida',
  401: 'Não autorizado',
  403: 'Proibido',
  404: 'Não encontrado',
  429: 'Limite excedido',
  500: 'Erro interno',
  502: 'Bad Gateway',
  503: 'Indisponível',
  504: 'Timeout',
};
export function HttpStatusBadge({ status }: { status: number }) {
  const tone =
    status >= 500
      ? 'danger'
      : status >= 400
        ? 'warning'
        : status >= 300
          ? 'info'
          : 'success';
  return (
    <span
      className={styles.status}
      title={statusLabels[status]}
      aria-label={`${status} ${statusLabels[status] ?? ''}`}
    >
      <StatusBadge tone={tone} dot={false}>
        {status}
      </StatusBadge>
    </span>
  );
}
