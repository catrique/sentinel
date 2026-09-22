import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { RequestsPeriod } from '../../models/request.model';
import type { RequestErrors } from './get-request-errors.model';
import { ANALYTICS_RECORD_LIMIT } from '../../models/request-analytics.model';

export class GetRequestErrorsQuery implements IQuery<RequestErrors> {
  constructor(
    private readonly period: RequestsPeriod,
    private readonly applicationId: string,
    private readonly limit = ANALYTICS_RECORD_LIMIT,
  ) {}

  execute(handler: QueriesHandlerService): Observable<RequestErrors> {
    const parameters = new URLSearchParams({
      period: this.period,
      limit: String(this.limit),
    });
    if (this.applicationId)
      parameters.set('application_id', this.applicationId);
    return handler.http.get<RequestErrors>(
      `/requests/errors?${parameters.toString()}`,
    );
  }
}
