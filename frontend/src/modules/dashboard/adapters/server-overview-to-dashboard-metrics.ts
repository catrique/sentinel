import { formatBytes } from '../../../shared/formatters/format-bytes';
import { formatDateTime } from '../../../shared/formatters/format-date-time';
import { formatPercentage } from '../../../shared/formatters/format-percentage';
import { formatUptime } from '../../../shared/formatters/format-uptime';
import type { Metric, StatusTone } from '../../../shared/models/metric.model';
import {
  summarizeCpuHistory,
  type CpuHistorySample,
} from '../../server/helpers/append-cpu-history';
import type { ServerOverview } from '../../server/queries/get-server-overview/get-server-overview.model';

function usageTone(percent: number): StatusTone {
  if (percent >= 90) return 'danger';
  if (percent >= 75) return 'warning';
  return 'info';
}

export function serverOverviewToDashboardMetrics(
  overview: ServerOverview,
  cpuHistory: readonly CpuHistorySample[],
): Metric[] {
  const cpuTrend = summarizeCpuHistory(cpuHistory, overview.cpu.percent);

  return [
    {
      label: 'CPU',
      value: formatPercentage(overview.cpu.percent),
      description: `${overview.cpu.logical_cores ?? '—'} processadores lógicos`,
      progress: overview.cpu.percent,
      tone: usageTone(overview.cpu.percent),
      trend: cpuTrend,
    },
    {
      label: 'Memória RAM',
      value: formatPercentage(overview.memory.percent),
      description: `${formatBytes(overview.memory.used_bytes)} de ${formatBytes(overview.memory.total_bytes)}`,
      progress: overview.memory.percent,
      tone: usageTone(overview.memory.percent),
    },
    {
      label: 'Armazenamento',
      value: formatPercentage(overview.disk.percent),
      description: `${formatBytes(overview.disk.used_bytes)} de ${formatBytes(overview.disk.total_bytes)}`,
      progress: overview.disk.percent,
      tone: usageTone(overview.disk.percent),
    },
    {
      label: 'Uptime',
      value: formatUptime(overview.uptime_seconds),
      description: `Desde ${formatDateTime(overview.boot_time)}`,
      tone: 'success',
    },
  ];
}
