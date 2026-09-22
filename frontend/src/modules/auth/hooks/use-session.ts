import { useCallback, useEffect, useRef, useState } from 'react';
import type { Subscription } from 'rxjs';
import { tokenStorageService } from '../../../core/auth/token-storage.service';
import { HttpError } from '../../../shared/networking/http/http-error';
import { queriesHandler } from '../../../shared/networking/queries/queries-handler.service';
import { GetStatusQuery } from '../../status/queries/get-status/get-status.query';
import { authService } from '../services/auth.service';

type SessionState =
  | { status: 'checking' | 'unavailable' | 'forbidden'; message: string }
  | { status: 'anonymous'; message: string }
  | { status: 'authenticated'; message: string };

export function useSession() {
  const [session, setSession] = useState<SessionState>({
    status: 'checking',
    message: '',
  });
  const subscription = useRef<Subscription | null>(null);

  const validateSession = useCallback(() => {
    subscription.current?.unsubscribe();
    if (!authService.hasStoredToken()) {
      setSession({ status: 'anonymous', message: '' });
      return;
    }
    setSession({ status: 'checking', message: '' });
    subscription.current = queriesHandler
      .handle(new GetStatusQuery())
      .subscribe({
        next: (response) =>
          setSession({ status: 'authenticated', message: response.message }),
        error: (error: unknown) => {
          if (error instanceof HttpError && error.status === 403) {
            setSession({
              status: 'forbidden',
              message: 'Acesso não autorizado para este dispositivo.',
            });
            return;
          }
          setSession(
            error instanceof HttpError && error.status === 401
              ? { status: 'anonymous', message: 'Sessão inválida ou expirada.' }
              : {
                  status: 'unavailable',
                  message:
                    'Não foi possível validar sua sessão. Verifique a conexão e tente novamente.',
                },
          );
        },
      });
  }, []);

  useEffect(() => {
    const unsubscribe = tokenStorageService.subscribeToClear(() => {
      setSession({
        status: 'anonymous',
        message: 'Sessão inválida ou expirada.',
      });
    });
    validateSession();
    return () => {
      unsubscribe();
      subscription.current?.unsubscribe();
    };
  }, [validateSession]);

  const logout = useCallback(() => {
    subscription.current?.unsubscribe();
    authService.endSession();
    setSession({ status: 'anonymous', message: '' });
  }, []);

  return { session, validateSession, logout };
}
