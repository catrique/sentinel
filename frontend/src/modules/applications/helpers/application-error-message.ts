import { HttpError } from '../../../shared/networking/http/http-error';

export function applicationErrorMessage(error: unknown): string {
  if (error instanceof HttpError && error.status === 404) {
    return 'O sistema solicitado não está configurado neste servidor.';
  }
  if (error instanceof HttpError && error.status === 401) {
    return 'Sua sessão expirou. Faça login novamente.';
  }
  return 'Não foi possível atualizar os sistemas. Uma nova tentativa será feita automaticamente.';
}
