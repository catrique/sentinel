import { useEffect, useState } from 'react';
import { Subscription } from 'rxjs';

import { requestErrorMessage } from '../helpers/request-error-message';
import type {
  EndpointSort,
  RequestFilters,
  RequestsBucket,
  RequestsPeriod,
} from '../models/request.model';
import type { EndpointStatistics } from '../queries/get-endpoint-statistics/get-endpoint-statistics.model';
import type { RecentRequests } from '../queries/get-recent-requests/get-recent-requests.model';
import type { RequestErrors } from '../queries/get-request-errors/get-request-errors.model';
import type { RequestsTimeseries } from '../queries/get-requests-timeseries/get-requests-timeseries.model';
import { requestsMonitoringService } from '../services/requests-monitoring.service';

interface RequestsPageData {
  timeseries: RequestsTimeseries | null;
  recent: RecentRequests | null;
  endpoints: EndpointStatistics | null;
  errors: RequestErrors | null;
  error: string | null;
}

type ResourceKey = 'timeseries' | 'recent' | 'endpoints' | 'errors';
type RequestsPageState = Omit<RequestsPageData, 'error'> & {
  failures: Partial<Record<ResourceKey, string>>;
};

function withoutFailure(
  failures: RequestsPageState['failures'],
  resource: ResourceKey,
): RequestsPageState['failures'] {
  const next = { ...failures };
  delete next[resource];
  return next;
}

export function useRequestsPageData(
  filters: RequestFilters,
  period: RequestsPeriod,
  bucket: RequestsBucket,
  sort: EndpointSort,
): RequestsPageData {
  const [state, setState] = useState<RequestsPageState>({
    timeseries: null,
    recent: null,
    endpoints: null,
    errors: null,
    failures: {},
  });

  useEffect(() => {
    const subscriptions = new Subscription();
    const onError = (resource: ResourceKey, error: unknown) =>
      setState((current) => ({
        ...current,
        failures: {
          ...current.failures,
          [resource]: requestErrorMessage(error),
        },
      }));

    subscriptions.add(
      requestsMonitoringService.watchTimeseries(period, bucket).subscribe({
        next: (event) =>
          event.kind === 'success'
            ? setState((current) => ({
                ...current,
                timeseries: event.data,
                failures: withoutFailure(current.failures, 'timeseries'),
              }))
            : onError('timeseries', event.error),
      }),
    );
    subscriptions.add(
      requestsMonitoringService.watchRecent(filters).subscribe({
        next: (event) =>
          event.kind === 'success'
            ? setState((current) => ({
                ...current,
                recent: event.data,
                failures: withoutFailure(current.failures, 'recent'),
              }))
            : onError('recent', event.error),
      }),
    );
    subscriptions.add(
      requestsMonitoringService
        .watchEndpoints(period, filters.applicationId, sort)
        .subscribe({
          next: (event) =>
            event.kind === 'success'
              ? setState((current) => ({
                  ...current,
                  endpoints: event.data,
                  failures: withoutFailure(current.failures, 'endpoints'),
                }))
              : onError('endpoints', event.error),
        }),
    );
    subscriptions.add(
      requestsMonitoringService
        .watchErrors(period, filters.applicationId)
        .subscribe({
          next: (event) =>
            event.kind === 'success'
              ? setState((current) => ({
                  ...current,
                  errors: event.data,
                  failures: withoutFailure(current.failures, 'errors'),
                }))
              : onError('errors', event.error),
        }),
    );

    return () => subscriptions.unsubscribe();
  }, [bucket, filters, period, sort]);

  return {
    timeseries: state.timeseries,
    recent: state.recent,
    endpoints: state.endpoints,
    errors: state.errors,
    error: Object.values(state.failures)[0] ?? null,
  };
}
