import { HttpError } from '../../../shared/networking/http/http-error';

export function serverErrorMessage(error: unknown): string {
  if (error instanceof HttpError && error.status === 403) {
    return 'Acesso não autorizado para este dispositivo.';
  }
  if (error instanceof HttpError && error.status === 401) {
    return 'Sua sessão expirou. Faça login novamente.';
  }
  return 'Não foi possível atualizar as métricas do servidor. Uma nova tentativa será feita automaticamente.';
}
