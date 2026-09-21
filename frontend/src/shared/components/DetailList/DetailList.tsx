import type { DetailItem } from '../../models/metric.model';
import styles from './DetailList.module.css';
export function DetailList({ items }: { items: readonly DetailItem[] }) {
  return (
    <dl className={styles.list}>
      {items.map((item) => (
        <div key={item.label}>
          <dt>{item.label}</dt>
          <dd>{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}
