export type RequestStatusGroup = '2xx' | '3xx' | '4xx' | '5xx';
export type RequestStatusFilter = '' | 'errors' | RequestStatusGroup | `${number}`;
export type RequestLatencyRange =
  | ''
  | 'under100'
  | '100to300'
  | '300to500'
  | '500to1000'
  | 'over1000'
  | 'slow';

export interface RequestFiltersState {
  search: string;
  applicationId: string;
  method: string;
  status: RequestStatusFilter;
  ip: string;
  endpoint: string;
  latencyRange: RequestLatencyRange;
}

export type RequestSortField =
  | 'timestamp'
  | 'application'
  | 'ip'
  | 'method'
  | 'path'
  | 'status'
  | 'latency_ms'
  | 'bytes_sent';
export type RequestSortDirection = 'asc' | 'desc';
export interface RequestSort {
  field: RequestSortField;
  direction: RequestSortDirection;
}

export interface RequestFilterOption {
  value: string;
  label: string;
}

export interface ActiveRequestFilter {
  key: keyof RequestFiltersState;
  label: string;
}

export const INITIAL_EXPLORER_FILTERS: RequestFiltersState = {
  search: '',
  applicationId: '',
  method: '',
  status: '',
  ip: '',
  endpoint: '',
  latencyRange: '',
};

export const DEFAULT_REQUEST_SORT: RequestSort = { field: 'timestamp', direction: 'desc' };
export const REQUEST_PAGE_SIZES = [25, 50, 100] as const;
export type RequestPageSize = (typeof REQUEST_PAGE_SIZES)[number];
export const RECENT_REQUEST_LIMIT = 100;
