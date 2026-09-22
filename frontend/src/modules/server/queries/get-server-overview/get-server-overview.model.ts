export interface ServerCpuMetrics {
  percent: number;
  physical_cores: number | null;
  logical_cores: number | null;
  cores: Array<{
    index: number;
    percent: number;
  }>;
}

export interface ServerMemoryMetrics {
  percent: number;
  total_bytes: number;
  used_bytes: number;
  available_bytes: number;
  cached_bytes: number | null;
  buffers_bytes: number | null;
}

export interface ServerSwapMetrics {
  percent: number | null;
  total_bytes: number | null;
  used_bytes: number | null;
  free_bytes: number | null;
  sin: number | null;
  sout: number | null;
}

export interface ServerDiskMetrics {
  path: string;
  percent: number;
  total_bytes: number;
  used_bytes: number;
  free_bytes: number;
}

export interface ServerLoadMetrics {
  one_minute: number;
  five_minutes: number;
  fifteen_minutes: number;
}

export interface ServerNetworkMetrics {
  bytes_sent: number;
  bytes_received: number;
  packets_sent: number;
  packets_received: number;
  upload_bytes_per_second: number | null;
  download_bytes_per_second: number | null;
}

export interface ServerDiskIODeviceMetrics {
  name: string;
  read_bytes_total: number;
  write_bytes_total: number;
  read_count: number;
  write_count: number;
  read_time: number | null;
  write_time: number | null;
  read_bytes_per_second: number | null;
  write_bytes_per_second: number | null;
  reads_per_second: number | null;
  writes_per_second: number | null;
}

export interface ServerDiskIOMetrics
  extends Omit<ServerDiskIODeviceMetrics, 'name'> {
  devices: ServerDiskIODeviceMetrics[];
}

export interface ServerOverview {
  sampled_at: string;
  sample_interval_seconds: number | null;
  hostname: string;
  platform: string;
  platform_release: string;
  architecture: string;
  uptime_seconds: number;
  boot_time: string;
  cpu: ServerCpuMetrics;
  memory: ServerMemoryMetrics;
  swap: ServerSwapMetrics;
  disk: ServerDiskMetrics;
  load: ServerLoadMetrics | null;
  network: ServerNetworkMetrics;
  disk_io: ServerDiskIOMetrics | null;
}
