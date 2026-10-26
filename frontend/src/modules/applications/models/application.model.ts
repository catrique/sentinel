export type ApplicationStatus =
  | 'online'
  | 'degraded'
  | 'offline'
  | 'unknown'
  | 'not_monitored'
  | 'unavailable'
  | 'partial';
export type ApplicationType = 'application' | 'orphan_route' | 'static_pattern' | 'technical_pattern' | 'unknown';
export type RuntimeState = ApplicationStatus | 'not_detected';
export type MonitoringCoverageState = 'full' | 'runtime_only' | 'http_only' | 'partial' | 'unavailable' | 'not_monitored';
export type TrafficStatus = 'active' | 'idle' | 'unavailable';
export type RequestTelemetryStatus =
  | 'active'
  | 'disabled'
  | 'unavailable'
  | 'not_configured';
export type ProcessStatus =
  | 'online'
  | 'offline'
  | 'errored'
  | 'not_found'
  | 'unavailable';

export interface Application {
  id: string;
  usage_kind?: 'web' | 'api' | 'worker' | 'infrastructure' | 'unknown';
  name: string;
  display_name?: string;
  raw_name?: string;
  type?: ApplicationType;
  discovery_source?: string;
  correlation_confidence?: number;
  correlation_state?: string;
  overall_status?: ApplicationStatus;
  runtime_status: RuntimeState;
  http_telemetry_status?: RequestTelemetryStatus;
  monitoring_coverage?: {
    state: MonitoringCoverageState;
    runtime: boolean;
    http_telemetry: boolean;
    latency: boolean;
    errors: boolean;
    availability_history: boolean;
  };
  reasons?: Array<{ code: string; message: string }>;
  short_reason?: string;
  detailed_reason?: string;
  host?: string | null;
  base_route?: string | null;
  host_id?: string | null;
  domains?: string[];
  routes?: string[];
  sources?: string[];
  status: ApplicationStatus;
  traffic_status: TrafficStatus;
  request_telemetry_status: RequestTelemetryStatus;
  cpu_percent: number | null;
  memory_bytes: number | null;
  requests_today: number | null;
  requests_last_7_days?: number | null;
  popularity_requests_last_7_days?: number | null;
  requests_7d?: number | null;
  requests_30d?: number | null;
  requests_last_24_hours?: number | null;
  p95?: number | null;
  errors_5xx?: number | null;
  restarts?: number;
  daily_requests?: Array<{ day: string; raw_requests: number | null; popularity_requests: number | null; http_4xx: number | null; http_5xx: number | null; reach_estimate?: number | null; technical_excluded?: number | null; coverage_state: 'complete' | 'partial' | 'none'; coverage_ratio: number }>;
  requests_last_hour: number | null;
  unique_ips_today: number | null;
  average_ms: number | null;
  p90_ms: number | null;
  p95_ms: number | null;
  p99_ms: number | null;
  '4xx': number | null;
  '5xx': number | null;
  error_rate_percent: number | null;
  restart_count: number;
  last_access_at: string | null;
  last_access_ip: string | null;
  request_coverage_from: string | null;
  request_coverage_to: string | null;
  request_events_loaded: number;
  request_coverage_truncated: boolean;
  last_start_at: string | null;
  last_publication_at: string | null;
}

export interface ApplicationProcess {
  name: string;
  pid: number | null;
  status: ProcessStatus;
  cpu_percent: number | null;
  memory_bytes: number | null;
  uptime_seconds: number | null;
  restart_count: number;
  last_start_at: string | null;
}

export interface Endpoint {
  method: string;
  endpoint: string;
  requests: number;
  average_ms: number;
  p90_ms: number;
  p95_ms: number;
  p99_ms: number;
  client_errors: number;
  server_errors: number;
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

export interface ApplicationRecentAccess {
  timestamp: string;
  client_ip: string | null;
  method: string;
  endpoint: string;
  status: number;
  latency_ms: number;
}

export interface ApplicationDetail extends Application {
  utilization_periods?: Record<string, { requests: number; raw_requests: number; technical_excluded: number; active_days: number; reach_estimate: number | null; reach_source: string; coverage: { coverage_ratio: number; observed_minutes: number; window_minutes: number; first_observed_at: string | null; sufficient: boolean }; source_state: string }>;
  sections?: Record<string, ApplicationSection>;
  process_manager: string | null;
  processes: ApplicationProcess[];
  uptime_seconds: number | null;
  restart_count: number;
  latency: {
    average_ms: number | null;
    p90_ms: number | null;
    p95_ms: number | null;
    p99_ms: number | null;
  };
  errors: {
    '4xx': number | null;
    '5xx': number | null;
    error_rate_percent: number | null;
  };
  http: {
    status: RequestTelemetryStatus;
    requests_today: number | null;
    requests_last_hour: number | null;
    unique_ips_today: number | null;
    last_access: {
      timestamp: string | null;
      client_ip: string | null;
    };
    latency: {
      average_ms: number | null;
      p90_ms: number | null;
      p95_ms: number | null;
      p99_ms: number | null;
    };
    errors: {
      '4xx': number | null;
      '5xx': number | null;
      error_rate_percent: number | null;
    };
    coverage: {
      coverage_from: string | null;
      coverage_to: string | null;
      events_loaded: number;
      partial: boolean;
    };
  };
  recent_accesses: ApplicationRecentAccess[];
  endpoints: Endpoint[];
  slowest_endpoints: Endpoint[];
  top_errors: ApplicationError[];
}

export interface ApplicationSection {
  available: boolean;
  reason_code: string | null;
  reason_message: string | null;
  data: unknown;
}
