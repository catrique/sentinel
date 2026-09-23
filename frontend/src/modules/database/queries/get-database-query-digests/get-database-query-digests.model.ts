import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';

export interface DatabaseQueryDigestItem {
  schema: string | null;
  digest: string | null;
  query: string;
  executions: number;
  timing: { total_ms: number | null; average_ms: number | null; max_ms: number | null };
  rows: { examined: number | null; sent: number | null };
  errors: number | null;
  warnings: number | null;
  first_seen: string | null;
  last_seen: string | null;
  referenced_tables: string[];
  referenced_columns: string[];
}

export interface DatabaseQueryDigests {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseQueryDigestItem[];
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
  table?: string;
  column?: string;
}
