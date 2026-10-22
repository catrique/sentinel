import { useEffect, useState } from 'react';

import { applicationErrorMessage } from '../helpers/application-error-message';
import type { Application } from '../models/application.model';
import { applicationsMonitoringService } from '../services/applications-monitoring.service';
import type { ApplicationDiscoveryDiagnostics } from '../services/applications-monitoring.service';

export function useApplications() {
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [diagnostics, setDiagnostics] = useState<ApplicationDiscoveryDiagnostics | null>(null);
  const [diagnosticsError, setDiagnosticsError] = useState<string | null>(null);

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

  useEffect(() => {
    const subscription = applicationsMonitoringService.watchDiscoveryDiagnostics().subscribe({
      next: (event) => {
        if (event.kind === 'error') {
          setDiagnosticsError(applicationErrorMessage(event.error));
          return;
        }
        setDiagnostics(event.data);
        setDiagnosticsError(null);
      },
    });
    return () => subscription.unsubscribe();
  }, []);

  return { applications, error, diagnostics, diagnosticsError };
}
