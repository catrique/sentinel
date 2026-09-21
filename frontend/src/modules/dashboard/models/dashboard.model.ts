import type {
  ChartPoint,
  Metric,
  StatusTone,
} from '../../../shared/models/metric.model';
export interface OverviewSummary {
  title: string;
  path: string;
  value: string;
  unit: string;
  description: string;
  rows: { label: string; value: string; tone: StatusTone }[];
}
export interface DashboardSnapshot {
  resources: Metric[];
  traffic: ChartPoint[];
  trafficTotal: string;
  summaries: OverviewSummary[];
}
