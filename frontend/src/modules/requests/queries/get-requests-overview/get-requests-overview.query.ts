import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { RequestsOverview } from './get-requests-overview.model';

export class GetRequestsOverviewQuery implements IQuery<RequestsOverview> {
  execute(handler: QueriesHandlerService): Observable<RequestsOverview> {
    return handler.http.get<RequestsOverview>('/requests/overview');
  }
}
