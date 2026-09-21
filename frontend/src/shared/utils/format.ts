export const formatNumber = (value: number): string =>
  new Intl.NumberFormat('pt-BR').format(value);
export const formatPercent = (value: number): string =>
  `${formatNumber(value)}%`;
export const formatMs = (value: number): string => `${formatNumber(value)} ms`;
