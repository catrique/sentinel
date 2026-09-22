import type { ServerOverview } from '../queries/get-server-overview/get-server-overview.model';

export interface NetworkRates {
  downloadBytesPerSecond: number | null;
  uploadBytesPerSecond: number | null;
}

export const emptyNetworkRates: NetworkRates = {
  downloadBytesPerSecond: null,
  uploadBytesPerSecond: null,
};

export function calculateNetworkRates(
  previous: ServerOverview | null,
  current: ServerOverview,
): NetworkRates {
  if (!previous) return emptyNetworkRates;

  const elapsedSeconds =
    (Date.parse(current.timestamp) - Date.parse(previous.timestamp)) / 1_000;
  const receivedBytes =
    current.network.bytes_received - previous.network.bytes_received;
  const sentBytes = current.network.bytes_sent - previous.network.bytes_sent;

  if (elapsedSeconds <= 0 || receivedBytes < 0 || sentBytes < 0) {
    return emptyNetworkRates;
  }

  return {
    downloadBytesPerSecond: receivedBytes / elapsedSeconds,
    uploadBytesPerSecond: sentBytes / elapsedSeconds,
  };
}
