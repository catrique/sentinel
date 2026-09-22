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
import type { DatabaseOverview } from '../queries/get-database-overview/get-database-overview.model';
import { GetDatabaseOverviewQuery } from '../queries/get-database-overview/get-database-overview.query';
import type { DatabaseProcesses } from '../queries/get-database-processes/get-database-processes.model';
import { GetDatabaseProcessesQuery } from '../queries/get-database-processes/get-database-processes.query';
import type { DatabaseSchemas } from '../queries/get-database-schemas/get-database-schemas.model';
import { GetDatabaseSchemasQuery } from '../queries/get-database-schemas/get-database-schemas.query';
import type { DatabaseTables } from '../queries/get-database-tables/get-database-tables.model';
import { GetDatabaseTablesQuery } from '../queries/get-database-tables/get-database-tables.query';
import type { DatabaseTimeseries } from '../queries/get-database-timeseries/get-database-timeseries.model';
import { GetDatabaseTimeseriesQuery } from '../queries/get-database-timeseries/get-database-timeseries.query';

const LIVE_INTERVAL_MS = 5_000;
const CATALOG_INTERVAL_MS = 30_000;

export type DatabasePollingEvent<T> =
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
  private readonly schemas$ = this.poll(
    () => queriesHandler.handle(new GetDatabaseSchemasQuery()),
    CATALOG_INTERVAL_MS,
  );
  private readonly tables$ = this.poll(
    () => queriesHandler.handle(new GetDatabaseTablesQuery()),
    CATALOG_INTERVAL_MS,
  );
  private readonly processes$ = this.poll(
    () => queriesHandler.handle(new GetDatabaseProcessesQuery()),
    LIVE_INTERVAL_MS,
  );

  watchOverview(): Observable<DatabasePollingEvent<DatabaseOverview>> {
    return this.overview$;
  }
  watchTimeseries(): Observable<DatabasePollingEvent<DatabaseTimeseries>> {
    return this.timeseries$;
  }
  watchSchemas(): Observable<DatabasePollingEvent<DatabaseSchemas>> {
    return this.schemas$;
  }
  watchTables(): Observable<DatabasePollingEvent<DatabaseTables>> {
    return this.tables$;
  }
  watchProcesses(): Observable<DatabasePollingEvent<DatabaseProcesses>> {
    return this.processes$;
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
        ),
      ),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}

export const databaseMonitoringService = new DatabaseMonitoringService();
