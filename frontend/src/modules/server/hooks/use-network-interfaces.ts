import { useEffect, useState } from 'react';

import { serverErrorMessage } from '../helpers/server-error-message';
import type { ServerNetworkInterface } from '../queries/get-network-interfaces/get-network-interfaces.model';
import { serverMonitoringService } from '../services/server-monitoring.service';

export function useNetworkInterfaces() {
  const [interfaces, setInterfaces] = useState<ServerNetworkInterface[] | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const subscription = serverMonitoringService
      .watchNetworkInterfaces()
      .subscribe({
        next: (event) => {
          if (event.kind === 'error') {
            setError(serverErrorMessage(event.error));
            return;
          }
          setInterfaces(event.data);
          setError(null);
        },
      });
    return () => subscription.unsubscribe();
  }, []);

  return { interfaces, error };
}
