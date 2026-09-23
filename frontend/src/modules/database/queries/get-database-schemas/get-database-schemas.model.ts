export type DatabaseSectionStatus = 'available' | 'unavailable' | 'disabled';

export interface DatabaseSchemaItem {
  schema: string;
  tables: number;
  data_bytes: number | null;
  index_bytes: number | null;
  total_bytes: number | null;
  data_free_bytes: number | null;
  relative_percent: number | null;
  predominant_engine: string | null;
  last_updated_at: string | null;
}

export interface DatabaseSchemas {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseSchemaItem[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}
