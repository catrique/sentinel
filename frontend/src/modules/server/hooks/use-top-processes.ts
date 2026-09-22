import { useEffect, useState } from 'react';

import { serverErrorMessage } from '../helpers/server-error-message';
import type { ServerProcess } from '../queries/get-top-processes/get-top-processes.model';
import { serverMonitoringService } from '../services/server-monitoring.service';

interface TopProcessesState {
  processes: ServerProcess[] | null;
  error: string | null;
}

export function useTopProcesses(limit = 10): TopProcessesState {
  const [state, setState] = useState<TopProcessesState>({
    processes: null,
    error: null,
  });

  useEffect(() => {
    const subscription = serverMonitoringService
      .watchTopProcesses(limit)
      .subscribe({
        next: (event) => {
          if (event.kind === 'error') {
            setState((current) => ({
              ...current,
              error: serverErrorMessage(event.error),
            }));
            return;
          }
          setState({ processes: event.data, error: null });
        },
      });

    return () => subscription.unsubscribe();
  }, [limit]);

  return state;
}
