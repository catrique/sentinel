import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { MonitoredHost, RemoteSnapshot } from './hosts-monitoring.service';
import { hostsMonitoringService } from './hosts-monitoring.service';

interface HostContextValue {
  hosts: MonitoredHost[];
  selected: MonitoredHost | null;
  snapshot: RemoteSnapshot | null;
  error: string | null;
  selectHost: (hostId: string) => void;
}

const HostContext = createContext<HostContextValue | null>(null);

export function HostProvider({ children }: { children: ReactNode }) {
  const [hosts, setHosts] = useState<MonitoredHost[]>([]);
  const [hostError, setHostError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState(() => sessionStorage.getItem('sentinel.host') ?? '');
  const [snapshot, setSnapshot] = useState<RemoteSnapshot | null>(null);
  const [snapshotError, setSnapshotError] = useState<string | null>(null);

  useEffect(() => {
    const subscription = hostsMonitoringService.watchHosts().subscribe(({ data, error }) => {
      if (data) {
        setHosts(data.items);
        setHostError(null);
        setSelectedId((current) => {
          if (data.items.some((host) => host.id === current)) return current;
          return (data.items.find((host) => host.mode === 'local') ?? data.items[0])?.id ?? '';
        });
      } else if (error) setHostError('Lista de hosts temporariamente indisponível.');
    });
    return () => subscription.unsubscribe();
  }, []);

  const selected = hosts.find((host) => host.id === selectedId) ?? hosts.find((host) => host.mode === 'local') ?? null;
  useEffect(() => {
    if (!selected || selected.mode !== 'agent') {
      setSnapshot(null);
      setSnapshotError(null);
      return;
    }
    const subscription = hostsMonitoringService.watchSnapshot(selected.id).subscribe(({ data, error }) => {
      if (data) { setSnapshot(data); setSnapshotError(null); }
      else if (error) setSnapshotError('Snapshot remoto indisponível.');
    });
    return () => subscription.unsubscribe();
  }, [selected?.id, selected?.mode]);

  useEffect(() => { if (selected) sessionStorage.setItem('sentinel.host', selected.id); }, [selected?.id]);

  const value = useMemo(() => ({
    hosts, selected, snapshot,
    error: snapshotError ?? hostError,
    selectHost: (hostId: string) => setSelectedId(hostId),
  }), [hosts, selected, snapshot, snapshotError, hostError]);
  return <HostContext.Provider value={value}>{children}</HostContext.Provider>;
}

export function useHostContext() {
  const context = useContext(HostContext);
  if (!context) throw new Error('useHostContext deve ser usado dentro de HostProvider.');
  return context;
}
