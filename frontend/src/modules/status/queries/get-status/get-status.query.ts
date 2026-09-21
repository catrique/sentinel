import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { GetStatusResponse } from './get-status.model';

export class GetStatusQuery implements IQuery<GetStatusResponse> {
  execute(handler: QueriesHandlerService): Observable<GetStatusResponse> {
    return handler.http.get<GetStatusResponse>('/status');
  }
}
