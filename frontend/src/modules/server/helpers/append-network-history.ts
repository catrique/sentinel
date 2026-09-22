import type { ServerOverview } from '../queries/get-server-overview/get-server-overview.model';

export const NETWORK_HISTORY_LIMIT = 150;

export interface NetworkHistorySample {
  sampledAt: string;
  download: number | null;
  upload: number | null;
}

export function appendNetworkHistory(
  history: readonly NetworkHistorySample[],
  overview: ServerOverview,
): NetworkHistorySample[] {
  if (history.at(-1)?.sampledAt === overview.sampled_at) return [...history];
  return [
    ...history,
    {
      sampledAt: overview.sampled_at,
      download: overview.network.download_bytes_per_second,
      upload: overview.network.upload_bytes_per_second,
    },
  ].slice(-NETWORK_HISTORY_LIMIT);
}
