import type { ChartPoint, Metric } from '../../../shared/models/metric.model';
export interface SlowQuery {
  id: string;
  application: string;
  duration: number;
  type: string;
  executedAt: string;
}
export interface DatabaseSnapshot {
  engine: string;
  version: string;
  metrics: Metric[];
  throughput: ChartPoint[];
  slowQueries: SlowQuery[];
}
