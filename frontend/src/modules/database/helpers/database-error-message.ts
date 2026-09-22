import { HttpError } from '../../../shared/networking/http/http-error';

export function databaseErrorMessage(error: unknown): string {
  if (error instanceof HttpError && error.status === 401) {
    return 'Sua sessão expirou. Faça login novamente.';
  }
  return 'Não foi possível atualizar o monitoramento MySQL. Uma nova tentativa será feita automaticamente.';
}
