import { catchError, exhaustMap, map, of, shareReplay, startWith, timer, type Observable } from 'rxjs';
import { queriesHandler } from '../../../shared/networking/queries/queries-handler.service';
import type { DatabaseOverview } from '../queries/get-database-overview/get-database-overview.model';
import { GetDatabaseOverviewQuery } from '../queries/get-database-overview/get-database-overview.query';
import type { DatabaseTimeseries } from '../queries/get-database-timeseries/get-database-timeseries.model';
import { GetDatabaseTimeseriesQuery } from '../queries/get-database-timeseries/get-database-timeseries.query';
import type { DatabaseProcesses } from '../queries/get-database-processes/get-database-processes.model';
import { GetDatabaseProcessesQuery, type DatabaseProcessParameters } from '../queries/get-database-processes/get-database-processes.query';
import type { DatabaseQueryDigestDetail, DatabaseQueryDigests, DatabaseQueryDigestParameters } from '../queries/get-database-query-digests/get-database-query-digests.model';
import { GetDatabaseQueryDigestsQuery } from '../queries/get-database-query-digests/get-database-query-digests.query';
import { GetDatabaseQueryDigestDetailQuery } from '../queries/get-database-query-digest-detail/get-database-query-digest-detail.query';

export type DatabasePollingEvent<T> =
  | { kind: 'refreshing' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; error: unknown };

export class DatabaseMonitoringService {
  private readonly overview$ = this.poll(
    () => queriesHandler.handle(new GetDatabaseOverviewQuery()), 60_000,
  );
  private readonly timeseries$ = this.poll(
    () => queriesHandler.handle(new GetDatabaseTimeseriesQuery()), 60_000,
  );

  watchOverview(): Observable<DatabasePollingEvent<DatabaseOverview>> { return this.overview$; }
  watchTimeseries(): Observable<DatabasePollingEvent<DatabaseTimeseries>> { return this.timeseries$; }
  watchProcesses(parameters: DatabaseProcessParameters = {}): Observable<DatabasePollingEvent<DatabaseProcesses>> {
    return this.poll(() => queriesHandler.handle(new GetDatabaseProcessesQuery(parameters)), 60_000);
  }
  watchQueryDigests(parameters: DatabaseQueryDigestParameters = {}): Observable<DatabasePollingEvent<DatabaseQueryDigests>> {
    return this.poll(() => queriesHandler.handle(new GetDatabaseQueryDigestsQuery(parameters)), 300_000);
  }
  getQueryDigestDetail(digest: string): Observable<DatabaseQueryDigestDetail> {
    return queriesHandler.handle(new GetDatabaseQueryDigestDetailQuery(digest));
  }

  private poll<T>(request: () => Observable<T>, interval: number): Observable<DatabasePollingEvent<T>> {
    return timer(0, interval).pipe(
      exhaustMap(() => request().pipe(
        map((data): DatabasePollingEvent<T> => ({ kind: 'success', data })),
        catchError((error: unknown) => of<DatabasePollingEvent<T>>({ kind: 'error', error })),
        startWith<DatabasePollingEvent<T>>({ kind: 'refreshing' }),
      )),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}

export const databaseMonitoringService = new DatabaseMonitoringService();
