export interface ServerNetworkInterface {
  name: string;
  is_loopback: boolean;
  bytes_sent: number;
  bytes_received: number;
  packets_sent: number;
  packets_received: number;
  errors_in: number;
  errors_out: number;
  drops_in: number;
  drops_out: number;
  upload_bytes_per_second: number | null;
  download_bytes_per_second: number | null;
  is_up: boolean | null;
  speed_mbps: number | null;
  mtu: number | null;
}
