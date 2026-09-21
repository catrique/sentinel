export type StatusTone = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

export interface Metric {
  label: string;
  value: string;
  unit?: string;
  description: string;
  progress?: number;
  tone?: StatusTone;
}

export interface ChartPoint {
  label: string;
  value: number;
}

export interface DetailItem {
  label: string;
  value: string;
}
