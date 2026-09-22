import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import type { ServerCpuMetrics } from '../../queries/get-server-overview/get-server-overview.model';
import styles from './CpuCoreUsage.module.css';

export function CpuCoreUsage({ cpu }: { cpu: ServerCpuMetrics }) {
  return (
    <section className={styles.panel} aria-labelledby='cpu-cores-title'>
      <header>
        <div>
          <h2 id='cpu-cores-title'>CPU por núcleo lógico</h2>
          <p>Uso observado na mesma janela da CPU total</p>
        </div>
        <strong>{formatPercentage(cpu.percent)}</strong>
      </header>
      <div className={styles.cores}>
        {cpu.cores.map((core) => (
          <div className={styles.core} key={core.index}>
            <div>
              <span>CPU {core.index}</span>
              <strong>{formatPercentage(core.percent)}</strong>
            </div>
            <meter
              min={0}
              max={100}
              value={core.percent}
              aria-label={`CPU ${core.index}: ${formatPercentage(core.percent)}`}
            />
          </div>
        ))}
      </div>
    </section>
  );
}
