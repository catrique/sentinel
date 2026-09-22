export interface ServerCpuMetrics {
  percent: number;
  physical_cores: number | null;
  logical_cores: number | null;
}

export interface ServerMemoryMetrics {
  percent: number;
  total_bytes: number;
  used_bytes: number;
  available_bytes: number;
}

export interface ServerSwapMetrics {
  percent: number;
  total_bytes: number;
  used_bytes: number;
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
}

export interface ServerOverview {
  timestamp: string;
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
}
