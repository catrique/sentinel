import type { Application } from '../models/application.model';

export type ApplicationSort = 'popular' | 'least' | 'requests';
export type ApplicationQuickFilter = 'all' | 'with-http' | 'without-http' | 'with-runtime' | 'without-runtime' | 'uncorrelated';

export function filterSortApplications(
  items: readonly Application[],
  search: string,
  status: string,
  sort: ApplicationSort,
  quickFilter: ApplicationQuickFilter = 'all',
): Application[] {
  const query = search.trim().toLocaleLowerCase('pt-BR');
  return items.filter((app) => {
    const searchable = `${app.display_name ?? app.name} ${app.domains?.join(' ') ?? ''} ${app.routes?.join(' ') ?? ''} ${app.discovery_source ?? ''}`;
    const hasHttp = app.http_telemetry_status ? app.http_telemetry_status === 'active' : app.request_telemetry_status === 'active';
    const hasRuntime = !!app.runtime_status && !['not_detected', 'unavailable', 'not_monitored'].includes(app.runtime_status);
    const uncorrelated = ['orphan_route', 'static_pattern', 'technical_pattern', 'unknown'].includes(app.type ?? '')
      || (app.correlation_state != null && !['fully_correlated', 'full'].includes(app.correlation_state));
    const statusMatches = status === 'all' || (app.overall_status ?? app.status) === status;
    const quickMatches = quickFilter === 'all'
      || (quickFilter === 'with-http' && hasHttp)
      || (quickFilter === 'without-http' && !hasHttp)
      || (quickFilter === 'with-runtime' && hasRuntime)
      || (quickFilter === 'without-runtime' && !hasRuntime)
      || (quickFilter === 'uncorrelated' && uncorrelated);
    return searchable.toLocaleLowerCase('pt-BR').includes(query) && statusMatches && quickMatches;
  }).slice().sort((a, b) => {
    const left = sort === 'requests' ? a.requests_today : a.popularity_requests_last_7_days;
    const right = sort === 'requests' ? b.requests_today : b.popularity_requests_last_7_days;
    if (left === null || left === undefined) return right === null || right === undefined ? a.name.localeCompare(b.name) : 1;
    if (right === null || right === undefined) return -1;
    const difference = left - right;
    return sort === 'least' ? difference : -difference;
  });
}
