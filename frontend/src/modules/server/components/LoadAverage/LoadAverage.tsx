import type { ServerLoadMetrics } from '../../queries/get-server-overview/get-server-overview.model';
import styles from './LoadAverage.module.css';

function formatLoad(value: number | undefined): string {
  return value === undefined
    ? '—'
    : new Intl.NumberFormat('pt-BR', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(value);
}

export function LoadAverage({
  load,
  logicalCores,
}: {
  load: ServerLoadMetrics | null;
  logicalCores: number | null;
}) {
  const values = [
    { label: '1 min', value: load?.one_minute },
    { label: '5 min', value: load?.five_minutes },
    { label: '15 min', value: load?.fifteen_minutes },
  ];

  return (
    <section className={styles.panel} aria-labelledby='load-average-title'>
      <header>
        <h2 id='load-average-title'>Load Average</h2>
        <p>
          Média de processos aguardando recursos · {logicalCores ?? '—'} CPUs
          lógicas
        </p>
      </header>
      <dl>
        {values.map((item) => (
          <div key={item.label}>
            <dt>{item.label}</dt>
            <dd>{formatLoad(item.value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
