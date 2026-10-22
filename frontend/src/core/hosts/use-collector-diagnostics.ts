import { useEffect, useState } from 'react';
import { catchError, exhaustMap, map, of, timer } from 'rxjs';
import { httpClientService } from '../../shared/networking/http/http-client.service';

export interface CollectorDiagnostics {
  collectors: Record<string, { state: string; sampled_at: string | null; detail: string | null;
    sources?: { id: string | null; state: string; processed_events: number;
      rejected_events: number; uncorrelated_events: number; last_event_at: string | null }[] }>;
}

export function useCollectorDiagnostics() {
  const [data, setData] = useState<CollectorDiagnostics | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const subscription = timer(0, 30_000).pipe(
      exhaustMap(() => httpClientService.get<CollectorDiagnostics>('/diagnostics/collectors').pipe(
        map((response) => ({ response, error: null as unknown })),
        catchError((cause: unknown) => of({ response: null, error: cause })),
      )),
    ).subscribe(({ response, error: cause }) => {
      if (response) { setData(response); setError(null); }
      else if (cause) setError('Diagnósticos de coleta indisponíveis.');
    });
    return () => subscription.unsubscribe();
  }, []);
  return { data, error };
}
