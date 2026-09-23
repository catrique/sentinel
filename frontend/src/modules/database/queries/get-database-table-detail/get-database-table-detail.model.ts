import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';
import type { DatabaseTableActivityItem } from '../get-database-table-activity/get-database-table-activity.model';
import type { DatabaseTableItem } from '../get-database-tables/get-database-tables.model';

export interface DatabaseColumnMetadata {
  name: string;
  ordinal_position: number;
  data_type: string;
  column_type: string;
  nullable: boolean;
  default: string | null;
  primary_key: boolean;
  auto_increment: boolean;
}

export interface DatabaseIndexMetadata {
  name: string;
  index_type: string | null;
  unique: boolean;
  columns: { name: string; position: number }[];
}

export interface DatabaseTableDetail {
  status: DatabaseSectionStatus;
  message: string;
  table: DatabaseTableItem | null;
  columns: DatabaseColumnMetadata[];
  indexes: DatabaseIndexMetadata[];
  activity: DatabaseTableActivityItem | null;
  columns_status: DatabaseSectionStatus;
  indexes_status: DatabaseSectionStatus;
}
