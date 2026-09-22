import { useEffect, useState } from 'react';

import { serverErrorMessage } from '../helpers/server-error-message';
import type { ServerFilesystem } from '../queries/get-filesystems/get-filesystems.model';
import { serverMonitoringService } from '../services/server-monitoring.service';

export function useFilesystems() {
  const [filesystems, setFilesystems] = useState<ServerFilesystem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const subscription = serverMonitoringService.watchFilesystems().subscribe({
      next: (event) => {
        if (event.kind === 'error') {
          setError(serverErrorMessage(event.error));
          return;
        }
        setFilesystems(event.data);
        setError(null);
      },
    });
    return () => subscription.unsubscribe();
  }, []);

  return { filesystems, error };
}
