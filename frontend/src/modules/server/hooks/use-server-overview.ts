import { useEffect, useState } from 'react';

import {
  appendCpuHistory,
  type CpuHistorySample,
} from '../helpers/append-cpu-history';
import { serverErrorMessage } from '../helpers/server-error-message';
import {
  appendNetworkHistory,
  type NetworkHistorySample,
} from '../helpers/append-network-history';
import type { ServerOverview } from '../queries/get-server-overview/get-server-overview.model';
import { serverMonitoringService } from '../services/server-monitoring.service';

interface ServerOverviewState {
  overview: ServerOverview | null;
  cpuHistory: CpuHistorySample[];
  networkHistory: NetworkHistorySample[];
  error: string | null;
}

export function useServerOverview(): ServerOverviewState {
  const [state, setState] = useState<ServerOverviewState>({
    overview: null,
    cpuHistory: [],
    networkHistory: [],
    error: null,
  });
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

        setState((current) => ({
          overview: event.data,
          cpuHistory: appendCpuHistory(current.cpuHistory, event.data),
          networkHistory: appendNetworkHistory(current.networkHistory, event.data),
          error: null,
        }));
      },
    });

    return () => subscription.unsubscribe();
  }, []);

  return state;
}
