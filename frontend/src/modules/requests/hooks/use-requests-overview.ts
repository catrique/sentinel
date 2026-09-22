import { useEffect, useState } from 'react';

import { requestErrorMessage } from '../helpers/request-error-message';
import type { RequestsOverview } from '../queries/get-requests-overview/get-requests-overview.model';
import { requestsMonitoringService } from '../services/requests-monitoring.service';

interface RequestsOverviewState {
  overview: RequestsOverview | null;
  error: string | null;
}

export function useRequestsOverview(): RequestsOverviewState {
  const [state, setState] = useState<RequestsOverviewState>({
    overview: null,
    error: null,
  });

  useEffect(() => {
    const subscription = requestsMonitoringService.watchOverview().subscribe({
      next: (event) => {
        if (event.kind === 'error') {
          setState((current) => ({
            ...current,
            error: requestErrorMessage(event.error),
          }));
          return;
        }
        setState({ overview: event.data, error: null });
      },
    });
    return () => subscription.unsubscribe();
  }, []);

  return state;
}
