import {
  catchError,
  exhaustMap,
  map,
  of,
  shareReplay,
  timer,
  type Observable,
} from 'rxjs';

import { queriesHandler } from '../../../shared/networking/queries/queries-handler.service';
import type { ApplicationDetail } from '../models/application.model';
import { GetApplicationQuery } from '../queries/get-application/get-application.query';
import type { ApplicationsResponse } from '../queries/list-applications/list-applications.model';
import { ListApplicationsQuery } from '../queries/list-applications/list-applications.query';

const POLLING_INTERVAL_MS = 15_000;

export type ApplicationsPollingEvent<T> =
  | { kind: 'success'; data: T }
  | { kind: 'error'; error: unknown };

export class ApplicationsMonitoringService {
  private readonly list$ = this.poll(() =>
    queriesHandler.handle(new ListApplicationsQuery()),
  );
  private readonly details = new Map<
    string,
    Observable<ApplicationsPollingEvent<ApplicationDetail>>
  >();

  watchList(): Observable<ApplicationsPollingEvent<ApplicationsResponse>> {
    return this.list$;
  }

  watchApplication(
    applicationId: string,
  ): Observable<ApplicationsPollingEvent<ApplicationDetail>> {
    const existing = this.details.get(applicationId);
    if (existing) return existing;
    const stream = this.poll(() =>
      queriesHandler.handle(new GetApplicationQuery(applicationId)),
    );
    this.details.set(applicationId, stream);
    return stream;
  }

  private poll<T>(
    request: () => Observable<T>,
  ): Observable<ApplicationsPollingEvent<T>> {
    return timer(0, POLLING_INTERVAL_MS).pipe(
      exhaustMap(() =>
        request().pipe(
          map((data): ApplicationsPollingEvent<T> => ({ kind: 'success', data })),
          catchError((error: unknown) =>
            of<ApplicationsPollingEvent<T>>({ kind: 'error', error }),
          ),
        ),
      ),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}

export const applicationsMonitoringService =
  new ApplicationsMonitoringService();
