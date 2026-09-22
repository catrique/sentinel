import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';

export interface DatabaseProcessItem {
  id: number;
  user: string;
  database: string | null;
  command: string;
  running_seconds: number | null;
  state: string | null;
  query_preview: string | null;
}

export interface DatabaseProcesses {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseProcessItem[];
}
