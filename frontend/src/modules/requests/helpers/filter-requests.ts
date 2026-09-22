import type {
  ActiveRequestFilter,
  RequestFilterOption,
  RequestFiltersState,
  RequestLatencyRange,
  RequestStatusFilter,
} from '../models/request-explorer.model';
import type { RecentRequest } from '../queries/get-recent-requests/get-recent-requests.model';

// Visual investigation threshold only; this does not define a production alert.
export const SLOW_REQUEST_THRESHOLD_MS = 500;

export const REQUEST_STATUS_OPTIONS: readonly { value: RequestStatusFilter; label: string }[] = [
  { value: '', label: 'Todos os status' },
  { value: '2xx', label: '2xx · Sucesso' },
  { value: '3xx', label: '3xx · Redirecionamento' },
  { value: '4xx', label: '4xx · Erro do cliente' },
  { value: '5xx', label: '5xx · Erro do servidor' },
  { value: 'errors', label: 'Somente erros (≥ 400)' },
];

export const REQUEST_LATENCY_OPTIONS: readonly { value: RequestLatencyRange; label: string }[] = [
  { value: '', label: 'Todas as latências' },
  { value: 'under100', label: '< 100 ms' },
  { value: '100to300', label: '100–< 300 ms' },
  { value: '300to500', label: '300–< 500 ms' },
  { value: '500to1000', label: '500 ms–1 s' },
  { value: 'over1000', label: '> 1 s' },
  { value: 'slow', label: `Lentas (≥ ${SLOW_REQUEST_THRESHOLD_MS} ms)` },
];

export function requestApplicationKey(record: RecentRequest): string {
  return record.application_id === null ? `name:${record.application}` : `id:${record.application_id}`;
}

function normalizeSearch(value: string): string {
  return value.trim().normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR');
}

function matchesStatus(status: number, filter: RequestStatusFilter): boolean {
  if (!filter) return true;
  if (filter === 'errors') return status >= 400;
  if (filter.endsWith('xx')) return Math.floor(status / 100) === Number(filter[0]);
  return status === Number(filter);
}

function matchesLatency(latency: number, range: RequestLatencyRange): boolean {
  switch (range) {
    case 'under100': return latency < 100;
    case '100to300': return latency >= 100 && latency < 300;
    case '300to500': return latency >= 300 && latency < 500;
    case '500to1000': return latency >= 500 && latency <= 1000;
    case 'over1000': return latency > 1000;
    case 'slow': return latency >= SLOW_REQUEST_THRESHOLD_MS;
    default: return true;
  }
}

export function filterRequests(
  records: readonly RecentRequest[],
  filters: RequestFiltersState,
): RecentRequest[] {
  const search = normalizeSearch(filters.search);
  const ip = normalizeSearch(filters.ip);
  const endpoint = normalizeSearch(filters.endpoint);

  return records.filter((record) => {
    if (filters.applicationId && requestApplicationKey(record) !== filters.applicationId) return false;
    if (filters.method && record.method !== filters.method) return false;
    if (!matchesStatus(record.status, filters.status)) return false;
    if (!matchesLatency(record.latency_ms, filters.latencyRange)) return false;
    if (ip && !normalizeSearch(record.ip ?? '').includes(ip)) return false;
    if (endpoint && !normalizeSearch(record.path).includes(endpoint)) return false;

    return !search || [record.path, record.ip ?? '', record.application, record.method, String(record.status)]
      .some((value) => normalizeSearch(value).includes(search));
  });
}

export function getActiveRequestFilters(
  filters: RequestFiltersState,
  applications: readonly RequestFilterOption[],
): ActiveRequestFilter[] {
  const labels: Record<keyof RequestFiltersState, string> = {
    search: `Busca: ${filters.search.trim()}`,
    applicationId: `Sistema: ${applications.find((option) => option.value === filters.applicationId)?.label ?? filters.applicationId}`,
    method: `Método: ${filters.method}`,
    status: `Status: ${REQUEST_STATUS_OPTIONS.find((option) => option.value === filters.status)?.label ?? filters.status}`,
    ip: `IP: ${filters.ip.trim()}`,
    endpoint: `Endpoint: ${filters.endpoint.trim()}`,
    latencyRange: `Latência: ${REQUEST_LATENCY_OPTIONS.find((option) => option.value === filters.latencyRange)?.label ?? ''}`,
  };

  return (Object.keys(filters) as (keyof RequestFiltersState)[])
    .filter((key) => filters[key].trim() !== '')
    .map((key) => ({ key, label: labels[key] }));
}
