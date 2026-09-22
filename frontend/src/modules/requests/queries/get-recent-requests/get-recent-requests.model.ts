import type { RequestCollectionMetadata } from '../../models/request-collection.model';

export interface RecentRequest {
  timestamp: string;
  application_id: string | null;
  application: string;
  ip: string | null;
  method: string;
  path: string;
  normalized_path: string;
  status: number;
  latency_ms: number;
  upstream_latency_ms: number | null;
  bytes_sent: number;
  user_agent: string | null;
}

export interface RecentRequests extends RequestCollectionMetadata {
  items: RecentRequest[];
}
