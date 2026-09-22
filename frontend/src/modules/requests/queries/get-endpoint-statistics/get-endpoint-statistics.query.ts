import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { EndpointSort, RequestsPeriod } from '../../models/request.model';
import type { EndpointStatistics } from './get-endpoint-statistics.model';
import { ANALYTICS_RECORD_LIMIT } from '../../models/request-analytics.model';

export class GetEndpointStatisticsQuery
  implements IQuery<EndpointStatistics>
{
  constructor(
    private readonly period: RequestsPeriod,
    private readonly applicationId: string,
    private readonly sort: EndpointSort,
    private readonly limit = ANALYTICS_RECORD_LIMIT,
  ) {}

  execute(handler: QueriesHandlerService): Observable<EndpointStatistics> {
    const parameters = new URLSearchParams({
      period: this.period,
      sort: this.sort,
      limit: String(this.limit),
    });
    if (this.applicationId)
      parameters.set('application_id', this.applicationId);
    return handler.http.get<EndpointStatistics>(
      `/requests/endpoints?${parameters.toString()}`,
    );
  }
}
