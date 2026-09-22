import type { RequestSortDirection } from './request-explorer.model';

export interface AnalyticsFiltersState {
  search: string;
  applicationId: string;
  method: string;
}

export type EndpointErrorFilter = '' | 'errors' | 'success' | '4xx' | '5xx';
export type EndpointLatencyFilter = '' | 'under50' | '50to100' | '100to300' | '300to500' | '500to1000' | 'over1000';
export interface EndpointFiltersState extends AnalyticsFiltersState {
  error: EndpointErrorFilter;
  latency: EndpointLatencyFilter;
}
export type ErrorStatusFilter = '' | '4xx' | '5xx' | `${number}`;
export interface ErrorFiltersState extends AnalyticsFiltersState {
  status: ErrorStatusFilter;
}

export interface AnalyticsSort<Field extends string> {
  field: Field;
  direction: RequestSortDirection;
}
export type EndpointSortField = 'application_name' | 'method' | 'endpoint' | 'requests'
  | 'average_ms' | 'p90_ms' | 'p95_ms' | 'p99_ms' | '4xx' | '5xx' | 'error_rate_percent';
export type ErrorSortField = 'status' | 'application_name' | 'method' | 'endpoint'
  | 'count' | 'last_seen' | 'average_latency_ms';
export type EndpointSortState = AnalyticsSort<EndpointSortField>;
export type ErrorSortState = AnalyticsSort<ErrorSortField>;

export const INITIAL_ENDPOINT_FILTERS: EndpointFiltersState = {
  search: '', applicationId: '', method: '', error: '', latency: '',
};
export const INITIAL_ERROR_FILTERS: ErrorFiltersState = {
  search: '', applicationId: '', method: '', status: '',
};
export const DEFAULT_ENDPOINT_SORT: EndpointSortState = { field: 'requests', direction: 'desc' };
export const DEFAULT_ERROR_SORT: ErrorSortState = { field: 'count', direction: 'desc' };
export const ANALYTICS_RECORD_LIMIT = 500;

export const ENDPOINT_ERROR_OPTIONS: readonly { value: EndpointErrorFilter; label: string }[] = [
  { value: '', label: 'Todos' }, { value: 'errors', label: 'Com erro' },
  { value: 'success', label: 'Sem erro' }, { value: '4xx', label: 'Com 4xx' },
  { value: '5xx', label: 'Com 5xx' },
];
export const ENDPOINT_LATENCY_OPTIONS: readonly { value: EndpointLatencyFilter; label: string }[] = [
  { value: '', label: 'Todas' }, { value: 'under50', label: '< 50 ms' },
  { value: '50to100', label: '50–< 100 ms' }, { value: '100to300', label: '100–< 300 ms' },
  { value: '300to500', label: '300–< 500 ms' }, { value: '500to1000', label: '500 ms–1 s' },
  { value: 'over1000', label: '> 1 s' },
];
