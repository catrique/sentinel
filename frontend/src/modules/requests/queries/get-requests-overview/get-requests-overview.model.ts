import type { RequestCollectionMetadata } from '../../models/request-collection.model';

export interface RequestsOverview extends RequestCollectionMetadata {
  requests: {
    today: number | null;
    last_hour: number | null;
    last_minute: number | null;
    last_second: number | null;
  };
  unique_ips: number | null;
  error_rate_percent: number | null;
  latency: {
    average_ms: number | null;
    p50_ms: number | null;
    p90_ms: number | null;
    p95_ms: number | null;
    p99_ms: number | null;
    max_ms: number | null;
  };
  status_groups: Record<'2xx' | '3xx' | '4xx' | '5xx', number>;
  status_codes: Record<string, number>;
  top_ips: TopRequestIp[];
  top_applications: TopRequestApplication[];
}

export interface TopRequestIp {
  ip: string;
  requests: number;
  '4xx': number;
  '5xx': number;
  last_seen: string;
}

export interface TopRequestApplication {
  application_id: string | null;
  application_name: string;
  requests: number;
  p95_ms: number;
  '4xx': number;
  '5xx': number;
  error_rate_percent: number;
}
