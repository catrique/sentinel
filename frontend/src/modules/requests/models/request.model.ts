import type { Metric } from '../../../shared/models/metric.model';
export interface RequestRecord {
  id: string;
  time: string;
  application: string;
  ip: string;
  method: string;
  endpoint: string;
  status: number;
  latency: number;
  minutesAgo: number;
}
export interface RequestFilters {
  application: string;
  method: string;
  status: string;
  endpoint: string;
  ip: string;
  period: string;
}
export interface RequestsSnapshot {
  metrics: Metric[];
  records: RequestRecord[];
}
