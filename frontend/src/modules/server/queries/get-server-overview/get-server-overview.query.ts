import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { ServerOverview } from './get-server-overview.model';

export class GetServerOverviewQuery implements IQuery<ServerOverview> {
  execute(handler: QueriesHandlerService): Observable<ServerOverview> {
    return handler.http.get<ServerOverview>('/server/overview');
  }
}
