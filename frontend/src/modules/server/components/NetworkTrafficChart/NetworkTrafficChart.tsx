import type { NetworkHistorySample } from '../../helpers/append-network-history';
import styles from './NetworkTrafficChart.module.css';

const WIDTH = 600;
const HEIGHT = 120;

function pathFor(
  history: readonly NetworkHistorySample[],
  key: 'download' | 'upload',
  maximum: number,
) {
  return history
    .map((sample, index) => {
      const value = sample[key];
      if (value === null) return '';
      const x = history.length === 1 ? WIDTH : (index / (history.length - 1)) * WIDTH;
      const y = HEIGHT - (value / maximum) * (HEIGHT - 8) - 4;
      const previousAvailable = index > 0 && history[index - 1][key] !== null;
      return `${previousAvailable ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
}

export function NetworkTrafficChart({ history }: { history: NetworkHistorySample[] }) {
  const values = history.flatMap((sample) => [sample.download, sample.upload]).filter((value): value is number => value !== null);
  const maximum = Math.max(1, ...values);

  return (
    <div className={styles.chart}>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role='img' aria-label='HistÃ³rico de download e upload dos Ãºltimos cinco minutos' preserveAspectRatio='none'>
        <path className={styles.grid} d={`M0,${HEIGHT / 2} H${WIDTH} M0,${HEIGHT - 1} H${WIDTH}`} />
        <path className={styles.download} d={pathFor(history, 'download', maximum)} />
        <path className={styles.upload} d={pathFor(history, 'upload', maximum)} />
      </svg>
      <div className={styles.legend}><span>Download</span><span>Upload</span><small>~5 min</small></div>
    </div>
  );
}
