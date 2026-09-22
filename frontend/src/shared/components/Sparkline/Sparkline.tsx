import styles from './Sparkline.module.css';

interface SparklineProps {
  values: readonly number[];
  label: string;
}

export function Sparkline({ values, label }: SparklineProps) {
  const points = values
    .map((value, index) => {
      const x = values.length === 1 ? 50 : (index / (values.length - 1)) * 100;
      const y = 30 - (Math.min(100, Math.max(0, value)) / 100) * 28;
      return `${x},${y}`;
    })
    .join(' ');

  return (
    <svg
      className={styles.sparkline}
      viewBox='0 0 100 32'
      preserveAspectRatio='none'
      role='img'
      aria-label={label}
    >
      <line x1='0' y1='30' x2='100' y2='30' />
      {points && <polyline points={points} />}
    </svg>
  );
}
