import type { RequestCollectionMetadata } from '../../models/request-collection.model';

export interface RequestErrorStatistic {
  application_id: string | null;
  application_name: string;
  method: string;
  endpoint: string;
  status: number;
  count: number;
  last_seen: string;
  average_latency_ms: number;
}

export interface RequestErrors extends RequestCollectionMetadata {
  items: RequestErrorStatistic[];
}
