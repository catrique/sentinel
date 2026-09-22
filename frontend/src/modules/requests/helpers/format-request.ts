const requestTimeFormatter = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit',
});
const fullTimestampFormatter = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'full', timeStyle: 'long',
});
const latencyFormatter = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

export function formatRequestTime(timestamp: string): string {
  return requestTimeFormatter.format(new Date(timestamp));
}

export function formatRequestTimestamp(timestamp: string): string {
  return fullTimestampFormatter.format(new Date(timestamp));
}

export function formatRequestLatency(milliseconds: number): string {
  return milliseconds >= 1000
    ? `${latencyFormatter.format(milliseconds / 1000)} s`
    : `${latencyFormatter.format(milliseconds)} ms`;
}
