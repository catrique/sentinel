import type { RequestCollectionMetadata } from '../../models/request-collection.model';

export interface RequestsOverview extends RequestCollectionMetadata {
  requests: {
    today: number;
    last_hour: number;
    last_minute: number;
    last_second: number;
  };
  unique_ips: number;
  error_rate_percent: number;
  latency: {
    average_ms: number;
    p50_ms: number;
    p90_ms: number;
    p95_ms: number;
    p99_ms: number;
    max_ms: number;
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
