import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { Subscription } from 'rxjs';

import { HttpError } from '../../../../shared/networking/http/http-error';
import { queriesHandler } from '../../../../shared/networking/queries/queries-handler.service';
import { AuthenticateUserQuery } from '../../queries/authenticate-user/authenticate-user.query';
import { authService } from '../../services/auth.service';
import styles from './LoginForm.module.css';

interface LoginFormProps {
  initialError?: string;
  onAuthenticated: () => void;
}

export function LoginForm({
  initialError = '',
  onAuthenticated,
}: LoginFormProps) {
  const [error, setError] = useState(initialError);
  const [loading, setLoading] = useState(false);
  const subscription = useRef<Subscription | null>(null);

  useEffect(() => () => subscription.current?.unsubscribe(), []);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (loading) return;
    setError('');
    setLoading(true);
    subscription.current?.unsubscribe();

    const form = new FormData(event.currentTarget);
    const query = new AuthenticateUserQuery({
      username: String(form.get('username') ?? ''),
      password: String(form.get('password') ?? ''),
    });

    subscription.current = queriesHandler.handle(query).subscribe({
      next: (response) => {
        authService.startSession(response);
        setLoading(false);
        onAuthenticated();
      },
      error: (error: unknown) => {
        if (error instanceof HttpError && error.status === 403) {
          setError('Acesso não autorizado para este dispositivo.');
        } else if (error instanceof HttpError && error.status === 401) {
          setError('Usuário ou senha inválidos.');
        } else {
          setError('Não foi possível entrar. Tente novamente.');
        }
        setLoading(false);
      },
    });
  };

  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      <label htmlFor='username'>Usuário</label>
      <input
        id='username'
        name='username'
        autoComplete='username'
        placeholder='Seu usuário'
        disabled={loading}
        required
      />

      <label htmlFor='password'>Senha</label>
      <input
        id='password'
        name='password'
        type='password'
        autoComplete='current-password'
        placeholder='Sua senha'
        disabled={loading}
        required
      />

      {error && (
        <p className={styles.error} role='alert'>
          {error}
        </p>
      )}

      <button type='submit' disabled={loading} aria-busy={loading}>
        {loading ? 'Entrando...' : 'Entrar'}
      </button>
    </form>
  );
}
