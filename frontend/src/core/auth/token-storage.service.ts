const tokenKey = 'sentinel_access_token';

export class TokenStorageService {
  private readonly clearListeners = new Set<() => void>();

  getToken(): string | null {
    return sessionStorage.getItem(tokenKey);
  }

  setToken(token: string): void {
    sessionStorage.setItem(tokenKey, token);
  }

  clearToken(): void {
    sessionStorage.removeItem(tokenKey);
    this.clearListeners.forEach((listener) => listener());
  }

  subscribeToClear(listener: () => void): () => void {
    this.clearListeners.add(listener);
    return () => {
      this.clearListeners.delete(listener);
    };
  }
}

export const tokenStorageService = new TokenStorageService();
