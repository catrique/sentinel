import type { AnalyticsFiltersState, EndpointFiltersState, EndpointLatencyFilter, EndpointSortState, ErrorFiltersState, ErrorSortState } from '../models/request-analytics.model';
import type { RequestPageSize } from '../models/request-explorer.model';
import type { EndpointStatistic } from '../queries/get-endpoint-statistics/get-endpoint-statistics.model';
import type { RequestErrorStatistic } from '../queries/get-request-errors/get-request-errors.model';

type AnalyticsRecord = Pick<EndpointStatistic, 'application_id' | 'application_name' | 'method' | 'endpoint'>;
const collator = new Intl.Collator('pt-BR', { sensitivity: 'base' });

export function analyticsApplicationKey(row: AnalyticsRecord): string {
  return row.application_id === null ? `name:${row.application_name}` : `id:${row.application_id}`;
}

function searchable(value: string): string {
  return value.trim().normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR');
}

function matchesBase(row: AnalyticsRecord, filters: AnalyticsFiltersState): boolean {
  return (!filters.applicationId || analyticsApplicationKey(row) === filters.applicationId)
    && (!filters.method || row.method === filters.method);
}

function matchesLatency(value: number, filter: EndpointLatencyFilter): boolean {
  switch (filter) {
    case 'under50': return value < 50;
    case '50to100': return value >= 50 && value < 100;
    case '100to300': return value >= 100 && value < 300;
    case '300to500': return value >= 300 && value < 500;
    case '500to1000': return value >= 500 && value <= 1000;
    case 'over1000': return value > 1000;
    default: return true;
  }
}

export function filterEndpoints(rows: readonly EndpointStatistic[], filters: EndpointFiltersState): EndpointStatistic[] {
  const search = searchable(filters.search);
  return rows.filter((row) => {
    if (!matchesBase(row, filters) || !matchesLatency(row.p95_ms, filters.latency)) return false;
    const errors = row['4xx'] + row['5xx'];
    if (filters.error === 'errors' && errors === 0) return false;
    if (filters.error === 'success' && errors !== 0) return false;
    if ((filters.error === '4xx' || filters.error === '5xx') && row[filters.error] === 0) return false;
    return !search || [row.application_name, row.method, row.endpoint].some((value) => searchable(value).includes(search));
  });
}

export function filterErrors(rows: readonly RequestErrorStatistic[], filters: ErrorFiltersState): RequestErrorStatistic[] {
  const search = searchable(filters.search);
  return rows.filter((row) => {
    if (!matchesBase(row, filters)) return false;
    if (filters.status === '4xx' || filters.status === '5xx') {
      if (Math.floor(row.status / 100) !== Number(filters.status[0])) return false;
    } else if (filters.status && row.status !== Number(filters.status)) return false;
    return !search || [row.application_name, row.method, row.endpoint, String(row.status)]
      .some((value) => searchable(value).includes(search));
  });
}

function compare(a: string | number, b: string | number): number {
  return typeof a === 'number' && typeof b === 'number' ? a - b : collator.compare(String(a), String(b));
}

function identity(row: AnalyticsRecord): string {
  return JSON.stringify([row.application_id, row.application_name, row.method, row.endpoint]);
}

export function sortEndpoints(rows: readonly EndpointStatistic[], sort: EndpointSortState): EndpointStatistic[] {
  const direction = sort.direction === 'asc' ? 1 : -1;
  return [...rows].sort((a, b) => compare(a[sort.field], b[sort.field]) * direction
    || collator.compare(identity(a), identity(b)));
}

export function sortErrors(rows: readonly RequestErrorStatistic[], sort: ErrorSortState): RequestErrorStatistic[] {
  const direction = sort.direction === 'asc' ? 1 : -1;
  return [...rows].sort((a, b) => {
    const left = sort.field === 'last_seen' ? Date.parse(a.last_seen) : a[sort.field];
    const right = sort.field === 'last_seen' ? Date.parse(b.last_seen) : b[sort.field];
    return compare(left, right) * direction || collator.compare(identity(a), identity(b)) || a.status - b.status;
  });
}

export function paginateAnalytics<T>(rows: readonly T[], page: number, pageSize: RequestPageSize) {
  const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
  const currentPage = Math.max(1, Math.min(Math.trunc(page) || 1, pageCount));
  return { pageCount, currentPage, items: rows.slice((currentPage - 1) * pageSize, currentPage * pageSize) };
}

export function analyticsFilterOptions(rows: readonly AnalyticsRecord[], selected: AnalyticsFiltersState) {
  const applications = new Map(rows.map((row) => [analyticsApplicationKey(row), row.application_name]));
  if (selected.applicationId && !applications.has(selected.applicationId)) {
    applications.set(selected.applicationId, selected.applicationId.slice(selected.applicationId.indexOf(':') + 1) + ' (fora da amostra)');
  }
  return {
    applications: [...applications].map(([value, label]) => ({ value, label })).sort((a, b) => collator.compare(a.label, b.label)),
    methods: [...new Set([...rows.map((row) => row.method), selected.method].filter(Boolean))].sort(),
  };
}
