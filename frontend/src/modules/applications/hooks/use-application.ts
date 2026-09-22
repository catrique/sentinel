import { useEffect, useState } from 'react';

import { applicationErrorMessage } from '../helpers/application-error-message';
import type { ApplicationDetail } from '../models/application.model';
import { applicationsMonitoringService } from '../services/applications-monitoring.service';

export function useApplication(applicationId?: string) {
  const [application, setApplication] = useState<ApplicationDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!applicationId) {
      setError('Identificador do sistema ausente.');
      return;
    }
    const subscription = applicationsMonitoringService
      .watchApplication(applicationId)
      .subscribe({
        next: (event) => {
          if (event.kind === 'error') {
            setError(applicationErrorMessage(event.error));
            return;
          }
          setApplication(event.data);
          setError(null);
        },
      });
    return () => subscription.unsubscribe();
  }, [applicationId]);

  return { application, error };
}
