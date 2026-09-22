import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';

export interface DatabaseTableItem {
  schema: string;
  table: string;
  engine: string | null;
  rows_estimate: number | null;
  data_bytes: number | null;
  index_bytes: number | null;
  total_bytes: number | null;
}

export interface DatabaseTables {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseTableItem[];
}
