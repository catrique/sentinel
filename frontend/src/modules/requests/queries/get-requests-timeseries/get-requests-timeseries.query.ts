import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { RequestsBucket, RequestsPeriod } from '../../models/request.model';
import type { RequestsTimeseries } from './get-requests-timeseries.model';

export class GetRequestsTimeseriesQuery implements IQuery<RequestsTimeseries> {
  constructor(
    private readonly period: RequestsPeriod,
    private readonly bucket: RequestsBucket,
  ) {}

  execute(handler: QueriesHandlerService): Observable<RequestsTimeseries> {
    const parameters = new URLSearchParams({
      period: this.period,
      bucket: this.bucket,
    });
    return handler.http.get<RequestsTimeseries>(
      `/requests/timeseries?${parameters.toString()}`,
    );
  }
}
