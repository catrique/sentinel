import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { RequestFilters } from '../../models/request.model';
import { RECENT_REQUEST_LIMIT } from '../../models/request-explorer.model';
import type { RecentRequests } from './get-recent-requests.model';

export class GetRecentRequestsQuery implements IQuery<RecentRequests> {
  constructor(
    private readonly filters: RequestFilters,
    private readonly limit = RECENT_REQUEST_LIMIT,
  ) {}

  execute(handler: QueriesHandlerService): Observable<RecentRequests> {
    const parameters = new URLSearchParams({ limit: String(this.limit) });
    if (this.filters.applicationId)
      parameters.set('application_id', this.filters.applicationId);
    if (this.filters.method) parameters.set('method', this.filters.method);
    if (this.filters.status) parameters.set('status', this.filters.status);
    if (this.filters.path) parameters.set('path', this.filters.path);
    if (this.filters.ip) parameters.set('ip', this.filters.ip);
    return handler.http.get<RecentRequests>(
      `/requests/recent?${parameters.toString()}`,
    );
  }
}
