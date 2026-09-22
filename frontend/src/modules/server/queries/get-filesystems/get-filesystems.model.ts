export interface ServerFilesystem {
  device: string;
  mountpoint: string;
  filesystem_type: string;
  total_bytes: number;
  used_bytes: number;
  free_bytes: number;
  percent: number;
}
