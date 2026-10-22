import type { Application } from '../models/application.model';

export type ApplicationSort = 'popular' | 'least' | 'requests';

export function filterSortApplications(
  items: readonly Application[],
  search: string,
  status: string,
  sort: ApplicationSort,
): Application[] {
  const query = search.trim().toLocaleLowerCase('pt-BR');
  return items.filter((app) => {
    const searchable = `${app.name} ${app.domains?.join(' ') ?? ''} ${app.routes?.join(' ') ?? ''}`;
    return searchable.toLocaleLowerCase('pt-BR').includes(query) && (status === 'all' || app.status === status);
  }).slice().sort((a, b) => {
    const left = sort === 'requests' ? a.requests_today : a.popularity_requests_last_7_days;
    const right = sort === 'requests' ? b.requests_today : b.popularity_requests_last_7_days;
    if (left === null || left === undefined) return right === null || right === undefined ? a.name.localeCompare(b.name) : 1;
    if (right === null || right === undefined) return -1;
    const difference = left - right;
    return sort === 'least' ? difference : -difference;
  });
}
