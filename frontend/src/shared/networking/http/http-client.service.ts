import { defer, type Observable } from 'rxjs';

import {
  tokenStorageService,
  type TokenStorageService,
} from '../../../core/auth/token-storage.service';
import { environment } from '../../../environments/environment';
import { HttpError } from './http-error';

type RequestOptions = Omit<RequestInit, 'body'> & {
  body?: unknown;
};

export class HttpClientService {
  constructor(
    private readonly baseUrl: string,
    private readonly tokenStorage: TokenStorageService,
  ) {}

  get<TResponse>(path: string): Observable<TResponse> {
    return this.request<TResponse>(path, { method: 'GET' });
  }

  post<TResponse>(path: string, body: unknown): Observable<TResponse> {
    return this.request<TResponse>(path, { method: 'POST', body });
  }

  private request<TResponse>(
    path: string,
    options: RequestOptions,
  ): Observable<TResponse> {
    return defer(async () => {
      const headers = this.buildHeaders(options);
      let response: Response;

      try {
        response = await fetch(this.buildUrl(path), {
          ...options,
          body:
            options.body === undefined
              ? undefined
              : JSON.stringify(options.body),
          headers,
        });
      } catch (cause) {
        throw new HttpError(
          0,
          'Não foi possível comunicar com o Sentinel.',
          cause,
        );
      }

      if (response.status === 401) {
        this.tokenStorage.clearToken();
        throw new HttpError(401, 'Sessão inválida ou expirada.');
      }
      if (response.status === 403) {
        throw new HttpError(403, 'Acesso não autorizado para este dispositivo.');
      }
      const responseBody = await this.readBody(response);
      if (!response.ok) {
        throw new HttpError(
          response.status,
          this.getErrorMessage(responseBody),
          responseBody,
        );
      }

      return responseBody as TResponse;
    });
  }

  private buildHeaders(options: RequestOptions): Headers {
    const headers = new Headers(options.headers);
    const token = this.tokenStorage.getToken();

    if (options.body !== undefined) {
      headers.set('Content-Type', 'application/json');
    }
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }

    return headers;
  }

  private buildUrl(path: string): string {
    const normalizedPath = path.startsWith('/') ? path : `/${path}`;
    const normalizedBaseUrl = this.baseUrl.replace(/\/+$/, '');
    return `${normalizedBaseUrl}${normalizedPath}`;
  }

  private async readBody(response: Response): Promise<unknown> {
    if (response.status === 204) {
      return undefined;
    }

    const text = await response.text();
    if (!text) {
      return undefined;
    }

    const contentType = response.headers.get('content-type') ?? '';
    return contentType.includes('application/json') ? JSON.parse(text) : text;
  }

  private getErrorMessage(body: unknown): string {
    if (
      typeof body === 'object' &&
      body !== null &&
      'detail' in body &&
      typeof body.detail === 'string'
    ) {
      return body.detail;
    }
    return 'Não foi possível comunicar com o Sentinel.';
  }
}

export const httpClientService = new HttpClientService(
  environment.apiBaseUrl,
  tokenStorageService,
);
