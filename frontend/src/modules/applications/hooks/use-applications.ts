import { useEffect, useState } from 'react';

import { applicationErrorMessage } from '../helpers/application-error-message';
import type { Application } from '../models/application.model';
import { applicationsMonitoringService } from '../services/applications-monitoring.service';

export function useApplications() {
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const subscription = applicationsMonitoringService.watchList().subscribe({
      next: (event) => {
        if (event.kind === 'error') {
          setError(applicationErrorMessage(event.error));
          return;
        }
        setApplications(event.data.items);
        setError(null);
      },
    });
    return () => subscription.unsubscribe();
  }, []);

  return { applications, error };
}
