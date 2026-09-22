import { useEffect, useState } from 'react';
import { Subscription, type Observable } from 'rxjs';
import { databaseErrorMessage } from '../helpers/database-error-message';
import type { DatabaseOverview } from '../queries/get-database-overview/get-database-overview.model';
import type { DatabaseProcesses } from '../queries/get-database-processes/get-database-processes.model';
import type { DatabaseSchemas } from '../queries/get-database-schemas/get-database-schemas.model';
import type { DatabaseTables } from '../queries/get-database-tables/get-database-tables.model';
import type { DatabaseTimeseries } from '../queries/get-database-timeseries/get-database-timeseries.model';
import { databaseMonitoringService } from '../services/database-monitoring.service';
import type { DatabasePollingEvent } from '../services/database-monitoring.service';

interface DatabasePageState {
  overview: DatabaseOverview | null;
  timeseries: DatabaseTimeseries | null;
  schemas: DatabaseSchemas | null;
  tables: DatabaseTables | null;
  processes: DatabaseProcesses | null;
  error: string | null;
}

const initialState: DatabasePageState = {
  overview: null,
  timeseries: null,
  schemas: null,
  tables: null,
  processes: null,
  error: null,
};

export function useDatabasePageData(): DatabasePageState {
  const [state, setState] = useState(initialState);
  useEffect(() => {
    const subscriptions = new Subscription();
    const watch = <T,>(
      stream: Observable<DatabasePollingEvent<T>>,
      update: (data: T) => void,
    ) => {
      subscriptions.add(
        stream.subscribe({
          next: (event) => {
            if (event.kind === 'error') {
              setState((current) => ({
                ...current,
                error: databaseErrorMessage(event.error),
              }));
              return;
            }
            update(event.data);
          },
        }),
      );
    };
    watch(databaseMonitoringService.watchOverview(), (overview) =>
      setState((current) => ({ ...current, overview, error: null })),
    );
    watch(databaseMonitoringService.watchTimeseries(), (timeseries) =>
      setState((current) => ({ ...current, timeseries, error: null })),
    );
    watch(databaseMonitoringService.watchSchemas(), (schemas) =>
      setState((current) => ({ ...current, schemas, error: null })),
    );
    watch(databaseMonitoringService.watchTables(), (tables) =>
      setState((current) => ({ ...current, tables, error: null })),
    );
    watch(databaseMonitoringService.watchProcesses(), (processes) =>
      setState((current) => ({ ...current, processes, error: null })),
    );
    return () => subscriptions.unsubscribe();
  }, []);
  return state;
}
