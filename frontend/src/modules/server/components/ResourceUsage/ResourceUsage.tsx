import { formatBytes } from '../../../../shared/formatters/format-bytes';
import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import { formatOptionalBytes } from '../../helpers/format-server-metric';
import type { ServerOverview } from '../../queries/get-server-overview/get-server-overview.model';
import { ServerMetricCard } from '../ServerMetricCard/ServerMetricCard';
import styles from './ResourceUsage.module.css';

export function ResourceUsage({ overview }: { overview: ServerOverview }) {
  const physicalCores = overview.cpu.physical_cores ?? '—';
  const logicalCores = overview.cpu.logical_cores ?? '—';

  return (
    <section className={styles.grid} aria-label='Uso de recursos'>
      <ServerMetricCard
        label='CPU'
        value={formatPercentage(overview.cpu.percent)}
        percent={overview.cpu.percent}
        detail={`${physicalCores} físicos · ${logicalCores} lógicos`}
      />
      <ServerMetricCard
        label='Memória RAM'
        value={formatPercentage(overview.memory.percent)}
        percent={overview.memory.percent}
        detail={`Usado ${formatBytes(overview.memory.used_bytes)} · Disponível ${formatBytes(overview.memory.available_bytes)} · Total ${formatBytes(overview.memory.total_bytes)}`}
      />
      <ServerMetricCard
        label='Disco'
        value={formatPercentage(overview.disk.percent)}
        percent={overview.disk.percent}
        detail={`${formatBytes(overview.disk.used_bytes)} / ${formatBytes(overview.disk.total_bytes)} · ${overview.disk.path}`}
      />
      <ServerMetricCard
        label='Swap'
        value={formatPercentage(overview.swap.percent)}
        percent={overview.swap.percent ?? undefined}
        detail={`${formatOptionalBytes(overview.swap.used_bytes)} / ${formatOptionalBytes(overview.swap.total_bytes)}`}
      />
    </section>
  );
}
