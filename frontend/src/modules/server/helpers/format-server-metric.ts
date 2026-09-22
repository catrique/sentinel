import { formatBytes } from '../../../shared/formatters/format-bytes';

export function formatOptionalBytes(value: number | null | undefined): string {
  return value === null || value === undefined ? 'â€”' : formatBytes(value);
}

export function formatRate(value: number | null | undefined): string {
  return value === null || value === undefined ? 'â€”' : `${formatBytes(value)}/s`;
}

export function formatOperations(value: number | null): string {
  if (value === null) return 'â€”';
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)} ops/s`;
}
