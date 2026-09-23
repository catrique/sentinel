import { useEffect, useState } from 'react';
import { databaseErrorMessage } from '../helpers/database-error-message';
import type { DatabaseOverview } from '../queries/get-database-overview/get-database-overview.model';
import { databaseMonitoringService } from '../services/database-monitoring.service';

export function useDatabaseOverview() {
  const [overview, setOverview] = useState<DatabaseOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const subscription = databaseMonitoringService.watchOverview().subscribe({
      next: (event) => {
        if (event.kind === 'error') {
          setError(databaseErrorMessage(event.error));
          return;
        }
        if (event.kind === 'refreshing') return;
        setOverview(event.data);
        setError(null);
      },
    });
    return () => subscription.unsubscribe();
  }, []);
  return { overview, error };
}
