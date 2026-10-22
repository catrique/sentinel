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
import type { ServerOverview } from '../queries/get-server-overview/get-server-overview.model';
import { GetServerOverviewQuery } from '../queries/get-server-overview/get-server-overview.query';
import type { ServerFilesystem } from '../queries/get-filesystems/get-filesystems.model';
import { GetFilesystemsQuery } from '../queries/get-filesystems/get-filesystems.query';
import type { ServerNetworkInterface } from '../queries/get-network-interfaces/get-network-interfaces.model';
import { GetNetworkInterfacesQuery } from '../queries/get-network-interfaces/get-network-interfaces.query';
import type { ServerProcess } from '../queries/get-top-processes/get-top-processes.model';
import { GetTopProcessesQuery } from '../queries/get-top-processes/get-top-processes.query';

const OVERVIEW_INTERVAL_MS = 5_000;
const PROCESSES_INTERVAL_MS = 15_000;
const FILESYSTEMS_INTERVAL_MS = 30_000;

export type PollingEvent<T> =
  | { kind: 'success'; data: T }
  | { kind: 'error'; error: unknown };

export class ServerMonitoringService {
  private readonly overview$ = this.poll(
    () => queriesHandler.handle(new GetServerOverviewQuery()), OVERVIEW_INTERVAL_MS,
  );
  private readonly filesystems$ = this.poll(
    () => queriesHandler.handle(new GetFilesystemsQuery()), FILESYSTEMS_INTERVAL_MS,
  );
  private readonly networkInterfaces$ = this.poll(
    () => queriesHandler.handle(new GetNetworkInterfacesQuery()), OVERVIEW_INTERVAL_MS,
  );
  private readonly processes = new Map<number, Observable<PollingEvent<ServerProcess[]>>>();

  watchOverview(): Observable<PollingEvent<ServerOverview>> {
    return this.overview$;
  }

  watchTopProcesses(limit = 10): Observable<PollingEvent<ServerProcess[]>> {
    const existing = this.processes.get(limit);
    if (existing) return existing;
    const stream = this.poll(
      () => queriesHandler.handle(new GetTopProcessesQuery(limit)),
      PROCESSES_INTERVAL_MS,
    );
    this.processes.set(limit, stream);
    return stream;
  }

  watchFilesystems(): Observable<PollingEvent<ServerFilesystem[]>> {
    return this.filesystems$;
  }

  watchNetworkInterfaces(): Observable<
    PollingEvent<ServerNetworkInterface[]>
  > {
    return this.networkInterfaces$;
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
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}

export const serverMonitoringService = new ServerMonitoringService();
