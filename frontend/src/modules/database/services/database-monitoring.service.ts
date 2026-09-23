import {
  catchError,
  exhaustMap,
  map,
  of,
  shareReplay,
  startWith,
  timer,
  type Observable,
} from 'rxjs';
import { queriesHandler } from '../../../shared/networking/queries/queries-handler.service';
import type { DatabaseOverview } from '../queries/get-database-overview/get-database-overview.model';
import { GetDatabaseOverviewQuery } from '../queries/get-database-overview/get-database-overview.query';
import type { DatabaseProcesses } from '../queries/get-database-processes/get-database-processes.model';
import { GetDatabaseProcessesQuery, type DatabaseProcessParameters } from '../queries/get-database-processes/get-database-processes.query';
import type { DatabaseQueryDigests, DatabaseQueryDigestParameters } from '../queries/get-database-query-digests/get-database-query-digests.model';
import { GetDatabaseQueryDigestsQuery } from '../queries/get-database-query-digests/get-database-query-digests.query';
import type { DatabaseSchemas } from '../queries/get-database-schemas/get-database-schemas.model';
import { GetDatabaseSchemasQuery, type DatabaseSchemaParameters } from '../queries/get-database-schemas/get-database-schemas.query';
import type { DatabaseTableActivity, DatabaseTableActivityParameters } from '../queries/get-database-table-activity/get-database-table-activity.model';
import { GetDatabaseTableActivityQuery } from '../queries/get-database-table-activity/get-database-table-activity.query';
import type { DatabaseTables } from '../queries/get-database-tables/get-database-tables.model';
import { GetDatabaseTablesQuery, type DatabaseTableParameters } from '../queries/get-database-tables/get-database-tables.query';
import type { DatabaseTimeseries } from '../queries/get-database-timeseries/get-database-timeseries.model';
import { GetDatabaseTimeseriesQuery } from '../queries/get-database-timeseries/get-database-timeseries.query';

const LIVE_INTERVAL_MS = 5_000;
const CATALOG_INTERVAL_MS = 30_000;
const INSIGHTS_INTERVAL_MS = 20_000;

export type DatabasePollingEvent<T> =
  | { kind: 'refreshing' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; error: unknown };

export class DatabaseMonitoringService {
  private readonly overview$ = this.poll(
    () => queriesHandler.handle(new GetDatabaseOverviewQuery()),
    LIVE_INTERVAL_MS,
  );
  private readonly timeseries$ = this.poll(
    () => queriesHandler.handle(new GetDatabaseTimeseriesQuery()),
    LIVE_INTERVAL_MS,
  );

  watchOverview(): Observable<DatabasePollingEvent<DatabaseOverview>> {
    return this.overview$;
  }
  watchTimeseries(): Observable<DatabasePollingEvent<DatabaseTimeseries>> {
    return this.timeseries$;
  }
  watchSchemas(parameters: DatabaseSchemaParameters = {}): Observable<DatabasePollingEvent<DatabaseSchemas>> {
    return this.poll(() => queriesHandler.handle(new GetDatabaseSchemasQuery(parameters)), CATALOG_INTERVAL_MS);
  }
  watchTables(parameters: DatabaseTableParameters = {}): Observable<DatabasePollingEvent<DatabaseTables>> {
    return this.poll(() => queriesHandler.handle(new GetDatabaseTablesQuery(parameters)), CATALOG_INTERVAL_MS);
  }
  watchProcesses(parameters: DatabaseProcessParameters = {}): Observable<DatabasePollingEvent<DatabaseProcesses>> {
    return this.poll(() => queriesHandler.handle(new GetDatabaseProcessesQuery(parameters)), LIVE_INTERVAL_MS);
  }
  watchQueryDigests(parameters: DatabaseQueryDigestParameters = {}): Observable<DatabasePollingEvent<DatabaseQueryDigests>> {
    return this.poll(() => queriesHandler.handle(new GetDatabaseQueryDigestsQuery(parameters)), INSIGHTS_INTERVAL_MS);
  }
  watchTableActivity(parameters: DatabaseTableActivityParameters = {}): Observable<DatabasePollingEvent<DatabaseTableActivity>> {
    return this.poll(() => queriesHandler.handle(new GetDatabaseTableActivityQuery(parameters)), INSIGHTS_INTERVAL_MS);
  }

  private poll<T>(
    request: () => Observable<T>,
    intervalMs: number,
  ): Observable<DatabasePollingEvent<T>> {
    return timer(0, intervalMs).pipe(
      exhaustMap(() =>
        request().pipe(
          map((data): DatabasePollingEvent<T> => ({ kind: 'success', data })),
          catchError((error: unknown) =>
            of<DatabasePollingEvent<T>>({ kind: 'error', error }),
          ),
          startWith<DatabasePollingEvent<T>>({ kind: 'refreshing' }),
        ),
      ),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}

export const databaseMonitoringService = new DatabaseMonitoringService();
