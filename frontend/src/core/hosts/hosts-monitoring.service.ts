import { catchError, exhaustMap, map, of, shareReplay, timer } from 'rxjs';
import { httpClientService } from '../../shared/networking/http/http-client.service';
import type { Application } from '../../modules/applications/models/application.model';
import type { DatabaseOverview } from '../../modules/database/queries/get-database-overview/get-database-overview.model';

export interface MonitoredHost {
  id: string;
  hostname: string;
  mode: 'local' | 'agent';
  status: string;
  sampled_at: string | null;
  last_seen_at: string | null;
}

export interface RemoteSnapshot {
  host_id: string;
  hostname: string;
  observed_at: string;
  system: { sampled_at: string | null; cpu_percent: number | null; memory_percent: number | null; memory_used_bytes: number | null };
  applications: Application[];
  mysql: DatabaseOverview;
  collectors: Record<string, unknown>;
}

export class HostsMonitoringService {
  watchHosts() {
    return timer(0, 30_000).pipe(
      exhaustMap(() => httpClientService.get<{ items: MonitoredHost[] }>('/hosts').pipe(
        map((data) => ({ data, error: null as unknown })),
        catchError((error: unknown) => of({ data: null, error })),
      )),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }

  watchSnapshot(hostId: string) {
    return timer(0, 15_000).pipe(
      exhaustMap(() => httpClientService.get<RemoteSnapshot>(`/hosts/${encodeURIComponent(hostId)}/snapshot`).pipe(
        map((data) => ({ data, error: null as unknown })),
        catchError((error: unknown) => of({ data: null, error })),
      )),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}

export const hostsMonitoringService = new HostsMonitoringService();
