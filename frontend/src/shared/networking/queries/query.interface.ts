import type { Observable } from 'rxjs';

import type { QueriesHandlerService } from './queries-handler.service';

export interface IQuery<TResponse> {
  execute(handler: QueriesHandlerService): Observable<TResponse>;
}
