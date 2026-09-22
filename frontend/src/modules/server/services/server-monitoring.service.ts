import {
  catchError,
  exhaustMap,
  map,
  of,
  timer,
  type Observable,
} from 'rxjs';

import { queriesHandler } from '../../../shared/networking/queries/queries-handler.service';
import type { ServerOverview } from '../queries/get-server-overview/get-server-overview.model';
import { GetServerOverviewQuery } from '../queries/get-server-overview/get-server-overview.query';
import type { ServerProcess } from '../queries/get-top-processes/get-top-processes.model';
import { GetTopProcessesQuery } from '../queries/get-top-processes/get-top-processes.query';

const OVERVIEW_INTERVAL_MS = 5_000;
const PROCESSES_INTERVAL_MS = 10_000;

export type PollingEvent<T> =
  | { kind: 'success'; data: T }
  | { kind: 'error'; error: unknown };

export class ServerMonitoringService {
  watchOverview(): Observable<PollingEvent<ServerOverview>> {
    return this.poll(
      () => queriesHandler.handle(new GetServerOverviewQuery()),
      OVERVIEW_INTERVAL_MS,
    );
  }

  watchTopProcesses(limit = 10): Observable<PollingEvent<ServerProcess[]>> {
    return this.poll(
      () => queriesHandler.handle(new GetTopProcessesQuery(limit)),
      PROCESSES_INTERVAL_MS,
    );
  }

  private poll<T>(
    request: () => Observable<T>,
    intervalMs: number,
  ): Observable<PollingEvent<T>> {
    return timer(0, intervalMs).pipe(
      exhaustMap(() =>
        request().pipe(
          map((data): PollingEvent<T> => ({ kind: 'success', data })),
          catchError((error: unknown) =>
            of<PollingEvent<T>>({ kind: 'error', error }),
          ),
        ),
      ),
    );
  }
}

export const serverMonitoringService = new ServerMonitoringService();
