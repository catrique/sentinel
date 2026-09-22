export type ApplicationStatus =
  | 'online'
  | 'degraded'
  | 'offline'
  | 'not_monitored'
  | 'unavailable';
export type TrafficStatus = 'active' | 'idle' | 'unavailable';
export type ProcessStatus =
  | 'online'
  | 'offline'
  | 'errored'
  | 'not_found'
  | 'unavailable';

export interface Application {
  id: string;
  name: string;
  status: ApplicationStatus;
  runtime_status: ApplicationStatus;
  traffic_status: TrafficStatus;
  cpu_percent: number;
  memory_bytes: number;
  requests_today: number;
  requests_last_hour: number;
  average_ms: number;
  p90_ms: number;
  p95_ms: number;
  p99_ms: number;
  '4xx': number;
  '5xx': number;
  error_rate_percent: number;
  last_access_at: string | null;
  last_restart_at: string | null;
  last_publication_at: string | null;
}

export interface ApplicationProcess {
  name: string;
  pid: number | null;
  status: ProcessStatus;
  cpu_percent: number;
  memory_bytes: number;
  uptime_seconds: number | null;
  restart_count: number;
  last_restart_at: string | null;
}

export interface Endpoint {
  method: string;
  endpoint: string;
  requests: number;
  average_ms: number;
  p90_ms: number;
  p95_ms: number;
  p99_ms: number;
  '4xx': number;
  '5xx': number;
  error_rate_percent: number;
}

export interface ApplicationError {
  status: number;
  method: string;
  endpoint: string;
  count: number;
  last_seen: string;
  average_latency_ms: number;
}

export interface ApplicationDetail extends Application {
  process_manager: string | null;
  processes: ApplicationProcess[];
  uptime_seconds: number | null;
  restart_count: number;
  latency: {
    average_ms: number;
    p90_ms: number;
    p95_ms: number;
    p99_ms: number;
  };
  errors: {
    '4xx': number;
    '5xx': number;
    error_rate_percent: number;
  };
  endpoints: Endpoint[];
  slowest_endpoints: Endpoint[];
  top_errors: ApplicationError[];
}
