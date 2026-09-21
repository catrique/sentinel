import type { ChartPoint } from '../../../shared/models/metric.model';

export type ApplicationStatus = 'online' | 'degraded' | 'offline';
export interface Application {
  id: string;
  name: string;
  description: string;
  status: ApplicationStatus;
  cpu: number;
  ramMb: number;
  requestsToday: number;
  p50: number;
  p90: number;
  p95: number;
  p99: number;
  errorRate: number;
  lastAccess: string;
  pid: number;
  port: number;
  uptime: string;
  lastRestart: string;
  lastDeploy: string;
}
export interface Endpoint {
  id: string;
  method: string;
  path: string;
  requests: number;
  average: number;
  p90: number;
  p95: number;
  p99: number;
  errors4xx: number;
  errors5xx: number;
}
export interface ApplicationDetail {
  endpoints: Endpoint[];
  latency: ChartPoint[];
  errors: {
    id: string;
    code: string;
    endpoint: string;
    occurrences: number;
    lastSeen: string;
  }[];
}
