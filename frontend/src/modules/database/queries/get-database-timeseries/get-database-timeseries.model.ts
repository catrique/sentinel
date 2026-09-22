import type { DatabaseStatus } from '../get-database-overview/get-database-overview.model';

export interface DatabaseTimeseriesPoint {
  timestamp: string;
  queries_per_second: number | null;
  connections: number | null;
  running_connections: number | null;
  cpu_percent: number | null;
  memory_bytes: number | null;
}

export interface DatabaseTimeseries {
  status: DatabaseStatus;
  message: string;
  items: DatabaseTimeseriesPoint[];
}
