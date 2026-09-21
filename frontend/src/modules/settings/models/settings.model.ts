import type { DetailItem } from '../../../shared/models/metric.model';
export interface SettingsGroup {
  title: string;
  description: string;
  items: DetailItem[];
}
