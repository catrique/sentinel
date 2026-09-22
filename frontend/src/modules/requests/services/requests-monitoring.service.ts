import {
  catchError,
  exhaustMap,
  map,
  of,
  timer,
  type Observable,
} from 'rxjs';

import { queriesHandler } from '../../../shared/networking/queries/queries-handler.service';
import type {
  EndpointSort,
  RequestFilters,
  RequestsBucket,
  RequestsPeriod,
} from '../models/request.model';
import type { EndpointStatistics } from '../queries/get-endpoint-statistics/get-endpoint-statistics.model';
import { GetEndpointStatisticsQuery } from '../queries/get-endpoint-statistics/get-endpoint-statistics.query';
import type { RecentRequests } from '../queries/get-recent-requests/get-recent-requests.model';
import { GetRecentRequestsQuery } from '../queries/get-recent-requests/get-recent-requests.query';
import type { RequestErrors } from '../queries/get-request-errors/get-request-errors.model';
import { GetRequestErrorsQuery } from '../queries/get-request-errors/get-request-errors.query';
import type { RequestsOverview } from '../queries/get-requests-overview/get-requests-overview.model';
import { GetRequestsOverviewQuery } from '../queries/get-requests-overview/get-requests-overview.query';
import type { RequestsTimeseries } from '../queries/get-requests-timeseries/get-requests-timeseries.model';
import { GetRequestsTimeseriesQuery } from '../queries/get-requests-timeseries/get-requests-timeseries.query';

const OVERVIEW_INTERVAL_MS = 5_000;
const RECENT_INTERVAL_MS = 5_000;
const TIMESERIES_INTERVAL_MS = 10_000;
const AGGREGATES_INTERVAL_MS = 15_000;

export type RequestsPollingEvent<T> =
  | { kind: 'success'; data: T }
  | { kind: 'error'; error: unknown };

export class RequestsMonitoringService {
  watchOverview(): Observable<RequestsPollingEvent<RequestsOverview>> {
    return this.poll(
      () => queriesHandler.handle(new GetRequestsOverviewQuery()),
      OVERVIEW_INTERVAL_MS,
    );
  }

  watchRecent(
    filters: RequestFilters,
  ): Observable<RequestsPollingEvent<RecentRequests>> {
    return this.poll(
      () => queriesHandler.handle(new GetRecentRequestsQuery(filters)),
      RECENT_INTERVAL_MS,
    );
  }

  watchTimeseries(
    period: RequestsPeriod,
    bucket: RequestsBucket,
  ): Observable<RequestsPollingEvent<RequestsTimeseries>> {
    return this.poll(
      () =>
        queriesHandler.handle(new GetRequestsTimeseriesQuery(period, bucket)),
      TIMESERIES_INTERVAL_MS,
    );
  }

  watchEndpoints(
    period: RequestsPeriod,
    applicationId: string,
    sort: EndpointSort,
  ): Observable<RequestsPollingEvent<EndpointStatistics>> {
    return this.poll(
      () =>
        queriesHandler.handle(
          new GetEndpointStatisticsQuery(period, applicationId, sort),
        ),
      AGGREGATES_INTERVAL_MS,
    );
  }

  watchErrors(
    period: RequestsPeriod,
    applicationId: string,
  ): Observable<RequestsPollingEvent<RequestErrors>> {
    return this.poll(
      () =>
        queriesHandler.handle(
          new GetRequestErrorsQuery(period, applicationId),
        ),
      AGGREGATES_INTERVAL_MS,
    );
  }

  private poll<T>(
    request: () => Observable<T>,
    intervalMs: number,
  ): Observable<RequestsPollingEvent<T>> {
    return timer(0, intervalMs).pipe(
      exhaustMap(() =>
        request().pipe(
          map((data): RequestsPollingEvent<T> => ({ kind: 'success', data })),
          catchError((error: unknown) =>
            of<RequestsPollingEvent<T>>({ kind: 'error', error }),
          ),
        ),
      ),
    );
  }
}

export const requestsMonitoringService = new RequestsMonitoringService();
