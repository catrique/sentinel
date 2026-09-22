import type { RequestCollectionMetadata } from '../../models/request-collection.model';

export interface RequestTimeseriesBucket {
  timestamp: string;
  requests: number;
  errors: number;
  average_latency_ms: number;
  p95_latency_ms: number;
}

export interface RequestsTimeseries extends RequestCollectionMetadata {
  period: string;
  bucket: string;
  buckets: RequestTimeseriesBucket[];
}
