import {
  tokenStorageService,
  type TokenStorageService,
} from '../../../core/auth/token-storage.service';
import type { AuthenticateUserResponse } from '../queries/authenticate-user/authenticate-user.model';

export class AuthService {
  constructor(private readonly tokenStorage: TokenStorageService) {}

  startSession(response: AuthenticateUserResponse): void {
    this.tokenStorage.setToken(response.access_token);
  }

  endSession(): void {
    this.tokenStorage.clearToken();
  }

  hasStoredToken(): boolean {
    return Boolean(this.tokenStorage.getToken());
  }
}

export const authService = new AuthService(tokenStorageService);
