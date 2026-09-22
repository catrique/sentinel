export type DatabaseSectionStatus = 'available' | 'unavailable' | 'disabled';

export interface DatabaseSchemaItem {
  schema: string;
  size_bytes: number | null;
  tables: number;
}

export interface DatabaseSchemas {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseSchemaItem[];
}
