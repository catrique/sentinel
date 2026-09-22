import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import { formatOptionalBytes } from '../../helpers/format-server-metric';
import type { ServerSwapMetrics } from '../../queries/get-server-overview/get-server-overview.model';
import styles from './SwapUsage.module.css';

export function SwapUsage({ swap }: { swap: ServerSwapMetrics }) {
  return (
    <section className={styles.panel} aria-labelledby='swap-title'>
      <header>
        <div>
          <h2 id='swap-title'>Swap</h2>
          <p>{formatOptionalBytes(swap.used_bytes)} / {formatOptionalBytes(swap.total_bytes)}</p>
        </div>
        <strong>{formatPercentage(swap.percent)}</strong>
      </header>
      {swap.percent === null ? (
        <div className={styles.unavailable}>MÃ©trica indisponÃ­vel</div>
      ) : (
        <meter min={0} max={100} value={swap.percent} aria-label='Uso de swap' />
      )}
      <dl>
        <div><dt>Livre</dt><dd>{formatOptionalBytes(swap.free_bytes)}</dd></div>
        <div><dt>Swap in</dt><dd>{formatOptionalBytes(swap.sin)}</dd></div>
        <div><dt>Swap out</dt><dd>{formatOptionalBytes(swap.sout)}</dd></div>
      </dl>
    </section>
  );
}
