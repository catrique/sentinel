import { useEffect, useState } from 'react';
import type { Observable } from 'rxjs';
import { databaseErrorMessage } from '../helpers/database-error-message';
import type { DatabaseOverview } from '../queries/get-database-overview/get-database-overview.model';
import type { DatabaseTimeseries } from '../queries/get-database-timeseries/get-database-timeseries.model';
import { databaseMonitoringService, type DatabasePollingEvent } from '../services/database-monitoring.service';

export interface DatabaseResource<T> {
  data: T | null;
  error: string | null;
  updating: boolean;
}

export function useDatabaseResource<T>(
  stream: Observable<DatabasePollingEvent<T>>,
): DatabaseResource<T> {
  const [resource, setResource] = useState<DatabaseResource<T>>({
    data: null,
    error: null,
    updating: true,
  });
  useEffect(() => {
    const subscription = stream.subscribe((event) => {
      if (event.kind === 'refreshing') {
        setResource((current) => ({ ...current, updating: true }));
      } else if (event.kind === 'error') {
        setResource((current) => ({
          ...current,
          error: databaseErrorMessage(event.error),
          updating: false,
        }));
      } else {
        setResource({ data: event.data, error: null, updating: false });
      }
    });
    return () => subscription.unsubscribe();
  }, [stream]);
  return resource;
}

export function useDatabasePageData(): {
  overview: DatabaseResource<DatabaseOverview>;
  timeseries: DatabaseResource<DatabaseTimeseries>;
} {
  return {
    overview: useDatabaseResource(databaseMonitoringService.watchOverview()),
    timeseries: useDatabaseResource(databaseMonitoringService.watchTimeseries()),
  };
}
