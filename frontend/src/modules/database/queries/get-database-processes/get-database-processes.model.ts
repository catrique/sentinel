import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';

export interface DatabaseProcessItem {
  id: number;
  user: string;
  host: string;
  database: string | null;
  command: string;
  running_seconds: number | null;
  state: string | null;
  query_preview: string | null;
  category: 'executing' | 'sleep' | 'daemon' | 'other';
}

export interface DatabaseProcesses {
  status: DatabaseSectionStatus;
  message: string;
  items: DatabaseProcessItem[];
  summary: {
    total: number;
    executing: number;
    sleep: number;
    daemon: number;
    other: number;
    longest_running_seconds: number | null;
  };
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}
