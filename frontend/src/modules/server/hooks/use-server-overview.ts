import { useEffect, useRef, useState } from 'react';

import {
  calculateNetworkRates,
  emptyNetworkRates,
  type NetworkRates,
} from '../helpers/calculate-network-rates';
import { serverErrorMessage } from '../helpers/server-error-message';
import type { ServerOverview } from '../queries/get-server-overview/get-server-overview.model';
import { serverMonitoringService } from '../services/server-monitoring.service';

interface ServerOverviewState {
  overview: ServerOverview | null;
  networkRates: NetworkRates;
  error: string | null;
}

export function useServerOverview(): ServerOverviewState {
  const [state, setState] = useState<ServerOverviewState>({
    overview: null,
    networkRates: emptyNetworkRates,
    error: null,
  });
  const previousOverview = useRef<ServerOverview | null>(null);

  useEffect(() => {
    const subscription = serverMonitoringService.watchOverview().subscribe({
      next: (event) => {
        if (event.kind === 'error') {
          setState((current) => ({
            ...current,
            error: serverErrorMessage(event.error),
          }));
          return;
        }

        const networkRates = calculateNetworkRates(
          previousOverview.current,
          event.data,
        );
        previousOverview.current = event.data;
        setState({ overview: event.data, networkRates, error: null });
      },
    });

    return () => subscription.unsubscribe();
  }, []);

  return state;
}
