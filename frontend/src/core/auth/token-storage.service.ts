const tokenKey = 'sentinel_access_token';

export class TokenStorageService {
  getToken(): string | null {
    return sessionStorage.getItem(tokenKey);
  }

  setToken(token: string): void {
    sessionStorage.setItem(tokenKey, token);
  }

  clearToken(): void {
    sessionStorage.removeItem(tokenKey);
  }
}

export const tokenStorageService = new TokenStorageService();
