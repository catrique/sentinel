import type { RequestCollectionMetadata } from '../../models/request-collection.model';

export interface EndpointStatistic {
  application_id: string | null;
  application_name: string;
  method: string;
  endpoint: string;
  requests: number;
  average_ms: number;
  p50_ms: number;
  p90_ms: number;
  p95_ms: number;
  p99_ms: number;
  max_ms: number;
  '4xx': number;
  '5xx': number;
  error_rate_percent: number;
}

export interface EndpointStatistics extends RequestCollectionMetadata {
  items: EndpointStatistic[];
}
