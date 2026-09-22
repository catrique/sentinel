import type { RequestCollectionMetadata } from '../../models/request-collection.model';

export interface RequestTimeseriesBucket {
  timestamp: string;
  requests: number;
  errors: number;
  average_latency_ms: number | null;
  p95_latency_ms: number | null;
}

export interface RequestsTimeseries extends RequestCollectionMetadata {
  period: string;
  bucket: string;
  buckets: RequestTimeseriesBucket[];
}
