export interface RequestFilters {
  applicationId: string;
  method: string;
  status: string;
  path: string;
  ip: string;
}

export type RequestsPeriod = '15m' | '1h' | '6h' | '24h';
export type RequestsBucket = 'second' | 'minute' | 'hour';
export type EndpointSort = 'requests' | 'p95' | 'errors';

export const initialRequestFilters: RequestFilters = {
  applicationId: '',
  method: '',
  status: '',
  path: '',
  ip: '',
};
