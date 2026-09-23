import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';

export interface DatabaseTableItem {
  schema: string;
  table: string;
  engine: string | null;
  rows_estimate: number | null;
  data_bytes: number | null;
  index_bytes: number | null;
  total_bytes: number | null;
  data_free_bytes: number | null;
  auto_increment: number | null;
  create_time: string | null;
  update_time: string | null;
}

export interface DatabaseTables {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseTableItem[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}
