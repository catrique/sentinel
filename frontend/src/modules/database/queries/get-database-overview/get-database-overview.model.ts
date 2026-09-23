export type DatabaseStatus = 'online' | 'offline' | 'unavailable' | 'disabled';

export interface DatabaseOverview {
  status: DatabaseStatus;
  message: string;
  sampled_at: string;
  server: { version: string | null; uptime_seconds: number | null };
  connections: {
    current: number | null;
    running: number | null;
    max: number | null;
    usage_percent: number | null;
    aborted: number | null;
  };
  queries: {
    per_second: number | null;
    selects_per_second: number | null;
    inserts_per_second: number | null;
    updates_per_second: number | null;
    deletes_per_second: number | null;
    slow_queries_total: number | null;
  };
  network: {
    received_bytes_per_second: number | null;
    sent_bytes_per_second: number | null;
  };
  buffer_pool: {
    total_bytes: number | null;
    data_bytes: number | null;
    dirty_bytes: number | null;
    free_bytes: number | null;
    usage_percent: number | null;
  };
  process: {
    pid: number;
    name: string;
    cpu_percent: number | null;
    memory_bytes: number | null;
  } | null;
  capabilities: {
    catalog_visibility: boolean;
    processlist: boolean;
    statement_digest: boolean;
    table_io_stats: boolean;
    column_metadata: boolean;
    index_metadata: boolean;
  };
}
