import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';

export interface DatabaseTableItem {
  schema: string;
  table: string;
  engine: string | null;
  rows_estimate: number;
  data_bytes: number;
  index_bytes: number;
  total_bytes: number;
}

export interface DatabaseTables {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseTableItem[];
}
