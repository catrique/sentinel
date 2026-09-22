import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { ApplicationsResponse } from './list-applications.model';

export class ListApplicationsQuery implements IQuery<ApplicationsResponse> {
  execute(handler: QueriesHandlerService): Observable<ApplicationsResponse> {
    return handler.http.get<ApplicationsResponse>('/applications');
  }
}
