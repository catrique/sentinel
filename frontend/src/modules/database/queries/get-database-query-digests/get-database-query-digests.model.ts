type DatabaseSectionStatus = 'available' | 'unavailable' | 'disabled';

export interface DatabaseQueryDigestItem {
  schema: string | null;
  digest: string | null;
  query: string;
  statement_type: string;
  tables: string[] | null;
  transactional: boolean;
  origin: 'sentinel' | 'unidentified';
  source_application: string | null;
  source_identification_method: string;
  source_confidence: 'high' | 'medium' | 'low' | 'none';
  endpoint: string;
  high_cost: boolean;
  executions: number;
  timing: { total_ms: number | null; average_ms: number | null; max_ms: number | null };
  rows: { examined: number | null; sent: number | null };
  errors: number | null;
  warnings: number | null;
  first_seen: string | null;
  last_seen: string | null;
  last_execution_at: string | null;
}

export interface DatabaseQueryDigestDetail {
  status: DatabaseSectionStatus;
  message: string;
  digest: DatabaseQueryDigestItem | null;
}

export interface DatabaseQueryDigests {
  status: DatabaseSectionStatus;
  message: string;
  sampled_at: string | null;
  items: DatabaseQueryDigestItem[];
  transactional_items: DatabaseQueryDigestItem[];
  coverage_limited: boolean;
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface DatabaseQueryDigestParameters {
  search?: string;
  schema?: string;
  sort?: 'executions' | 'total_ms' | 'average_ms' | 'max_ms' | 'rows_examined' | 'rows_sent' | 'errors' | 'last_seen';
  direction?: 'asc' | 'desc';
  page?: number;
  pageSize?: number;
  errorsOnly?: boolean;
}
