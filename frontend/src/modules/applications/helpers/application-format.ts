import { formatDateTime } from '../../../shared/formatters/format-date-time';
import { formatNumber } from '../../../shared/utils/format';

export function formatBytes(value: number | null): string {
  if (value === null) return '—';
  if (value < 1024) return `${value} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let amount = value / 1024;
  let unit = units[0];
  for (let index = 1; index < units.length && amount >= 1024; index += 1) {
    amount /= 1024;
    unit = units[index];
  }
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(amount)} ${unit}`;
}

export function formatDuration(seconds: number | null): string {
  if (seconds === null) return '—';
  const days = Math.floor(seconds / 86_400);
  const hours = Math.floor((seconds % 86_400) / 3_600);
  const minutes = Math.floor((seconds % 3_600) / 60);
  if (days) return `${formatNumber(days)}d ${hours}h`;
  if (hours) return `${hours}h ${minutes}min`;
  return `${minutes}min`;
}

export function formatOptionalDate(value: string | null): string {
  return value ? formatDateTime(value) : '—';
}

export function formatRelativeDate(value: string | null): string {
  if (!value) return '—';
  const timestamp = new Date(value).getTime();
  if (!Number.isFinite(timestamp)) return '—';
  const seconds = Math.round((timestamp - Date.now()) / 1_000);
  const absoluteSeconds = Math.abs(seconds);
  const [amount, unit] =
    absoluteSeconds < 60
      ? [seconds, 'second']
      : absoluteSeconds < 3_600
        ? [Math.round(seconds / 60), 'minute']
        : absoluteSeconds < 86_400
          ? [Math.round(seconds / 3_600), 'hour']
          : [Math.round(seconds / 86_400), 'day'];
  return new Intl.RelativeTimeFormat('pt-BR', { numeric: 'auto' }).format(
    amount,
    unit as Intl.RelativeTimeFormatUnit,
  );
}
