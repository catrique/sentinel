import { HttpError } from '../../../shared/networking/http/http-error';

export function requestErrorMessage(error: unknown): string {
  if (error instanceof HttpError && error.status === 403) {
    return 'Acesso não autorizado para este dispositivo.';
  }
  if (error instanceof HttpError && error.status === 401) {
    return 'Sua sessão expirou. Faça login novamente.';
  }
  return 'Não foi possível atualizar o monitoramento HTTP. Uma nova tentativa será feita automaticamente.';
}
