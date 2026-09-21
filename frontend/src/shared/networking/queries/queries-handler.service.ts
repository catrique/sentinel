import type { Observable } from 'rxjs';

import { httpClientService, type HttpClientService } from '../http/http-client.service';
import type { IQuery } from './query.interface';

export class QueriesHandlerService {
  constructor(public readonly http: HttpClientService) {}

  handle<TResponse>(query: IQuery<TResponse>): Observable<TResponse> {
    return query.execute(this);
  }
}

export const queriesHandler = new QueriesHandlerService(httpClientService);
