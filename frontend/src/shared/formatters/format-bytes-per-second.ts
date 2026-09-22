import { formatBytes } from './format-bytes';

export function formatBytesPerSecond(bytesPerSecond: number | null): string {
  return bytesPerSecond === null ? '—' : `${formatBytes(bytesPerSecond)}/s`;
}
