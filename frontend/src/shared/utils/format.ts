export const formatNumber = (value: number | null | undefined): string =>
  value === null || value === undefined
    ? '—'
    : new Intl.NumberFormat('pt-BR').format(value);
export const formatPercent = (value: number | null | undefined): string =>
  value === null || value === undefined ? '—' : `${formatNumber(value)}%`;
export const formatMs = (value: number | null | undefined): string =>
  value === null || value === undefined ? '—' : `${formatNumber(value)} ms`;
