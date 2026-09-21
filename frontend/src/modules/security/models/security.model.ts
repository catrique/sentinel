import type { Metric } from '../../../shared/models/metric.model';
export interface SecuritySource {
  ip: string;
  score: number;
  requests: number;
  notFound: number;
  forbidden: number;
  lastSeen: string;
  blocked: boolean;
}
export interface SecurityTarget {
  path: string;
  attempts: number;
}
export interface SecuritySnapshot {
  metrics: Metric[];
  sources: SecuritySource[];
  targets: SecurityTarget[];
}
