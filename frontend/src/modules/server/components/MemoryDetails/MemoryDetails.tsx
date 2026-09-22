import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import { formatOptionalBytes } from '../../helpers/format-server-metric';
import type { ServerMemoryMetrics } from '../../queries/get-server-overview/get-server-overview.model';
import styles from './MemoryDetails.module.css';

export function MemoryDetails({ memory }: { memory: ServerMemoryMetrics }) {
  const details = [
    ['Usado', formatOptionalBytes(memory.used_bytes)],
    ['DisponÃ­vel', formatOptionalBytes(memory.available_bytes)],
    ['Total', formatOptionalBytes(memory.total_bytes)],
    ['Cache', formatOptionalBytes(memory.cached_bytes)],
    ['Buffers', formatOptionalBytes(memory.buffers_bytes)],
  ];

  return (
    <section className={styles.panel} aria-labelledby='memory-title'>
      <header>
        <div>
          <h2 id='memory-title'>MemÃ³ria RAM</h2>
          <p>MemÃ³ria fÃ­sica observada pelo sistema operacional</p>
        </div>
        <strong>{formatPercentage(memory.percent)}</strong>
      </header>
      <meter min={0} max={100} value={memory.percent} aria-label='Uso de RAM' />
      <dl>
        {details.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
