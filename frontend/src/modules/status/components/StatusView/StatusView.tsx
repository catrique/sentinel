import { useEffect, useState } from 'react';

import { HttpError } from '../../../../shared/networking/http/http-error';
import { queriesHandler } from '../../../../shared/networking/queries/queries-handler.service';
import { GetStatusQuery } from '../../queries/get-status/get-status.query';
import styles from './StatusView.module.css';

interface StatusViewProps {
  onLogout: () => void;
  onSessionExpired: (message: string) => void;
}

export function StatusView({ onLogout, onSessionExpired }: StatusViewProps) {
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    const subscription = queriesHandler.handle(new GetStatusQuery()).subscribe({
      next: (response) => setMessage(response.message),
      error: (requestError: unknown) => {
        if (requestError instanceof HttpError && requestError.status === 401) {
          onSessionExpired('Sessão inválida ou expirada.');
          return;
        }
        setError(
          requestError instanceof Error
            ? requestError.message
            : 'Não foi possível consultar o status.',
        );
      },
    });

    return () => subscription.unsubscribe();
  }, [onSessionExpired]);

  if (error) {
    return <p className={styles.error} role='alert'>{error}</p>;
  }

  if (!message) {
    return <p className={styles.loading}>Consultando...</p>;
  }

  return (
    <div className={styles.statusView}>
      <p className={styles.statusMessage}>{message}</p>
      <button type='button' onClick={onLogout}>
        Sair
      </button>
    </div>
  );
}
