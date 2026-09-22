import { formatBytes } from '../../helpers/database-format';
import type { DatabaseOverview } from '../../queries/get-database-overview/get-database-overview.model';
import styles from './BufferPoolPanel.module.css';

export function BufferPoolPanel({ bufferPool }: { bufferPool: DatabaseOverview['buffer_pool'] }) {
  const items = [
    ['Usado', bufferPool.total_bytes !== null && bufferPool.free_bytes !== null ? bufferPool.total_bytes - bufferPool.free_bytes : null],
    ['Livre', bufferPool.free_bytes],
    ['Dirty', bufferPool.dirty_bytes],
    ['Dados', bufferPool.data_bytes],
    ['Total', bufferPool.total_bytes],
  ] as const;
  return (
    <dl className={styles.grid}>
      {items.map(([label, value]) => (
        <div key={label}><dt>{label}</dt><dd>{formatBytes(value)}</dd></div>
      ))}
      <div><dt>Utilização</dt><dd>{bufferPool.usage_percent === null ? '—' : `${bufferPool.usage_percent}%`}</dd></div>
    </dl>
  );
}
