import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';

export interface DatabaseTableActivityItem {
  schema: string;
  table: string;
  operations: number | null;
  reads: number | null;
  writes: number | null;
  fetches: number | null;
  inserts: number | null;
  updates: number | null;
  deletes: number | null;
  total_wait_ms: number | null;
}

export interface DatabaseTableActivity {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseTableActivityItem[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface DatabaseTableActivityParameters {
  search?: string;
  schema?: string;
  sort?: 'schema' | 'table' | 'operations' | 'reads' | 'writes' | 'inserts' | 'updates' | 'deletes' | 'total_wait_ms';
  direction?: 'asc' | 'desc';
  page?: number;
  pageSize?: number;
}
