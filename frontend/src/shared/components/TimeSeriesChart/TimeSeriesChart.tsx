import { useId } from 'react';
import type { ChartPoint } from '../../models/metric.model';
import styles from './TimeSeriesChart.module.css';

interface TimeSeriesChartProps {
  points: readonly ChartPoint[];
  label: string;
  unit: string;
}
export function TimeSeriesChart({ points, label, unit }: TimeSeriesChartProps) {
  const id = useId();
  const width = 960,
    height = 170;
  const max = Math.max(...points.map((point) => point.value), 1) * 1.2;
  const coordinates = points
    .map(
      (point, index) =>
        `${(index * width) / Math.max(points.length - 1, 1)},${height - (point.value / max) * height}`,
    )
    .join(' ');
  const labels = points.filter(
    (_, index) =>
      index % Math.max(1, Math.floor((points.length - 1) / 6)) === 0,
  );
  return (
    <div className={styles.chart}>
      <div className={styles.legend}>
        <span className={styles.dot} />
        {label}
        <span className={styles.unit}>{unit} · simulado</span>
      </div>
      <div className={styles.plot}>
        <div className={styles.axis}>
          {[max, max / 2, 0].map((value) => (
            <span key={value}>{Math.round(value)}</span>
          ))}
        </div>
        <svg
          viewBox={`0 0 ${width} ${height}`}
          preserveAspectRatio='none'
          role='img'
          aria-labelledby={id}
        >
          <title id={id}>
            {label}: série demonstrativa, mínimo{' '}
            {Math.min(...points.map((point) => point.value))} e máximo{' '}
            {Math.max(...points.map((point) => point.value))} {unit}.
          </title>
          {[0, height / 2, height].map((y) => (
            <line
              key={y}
              x1={0}
              y1={y}
              x2={width}
              y2={y}
              className={styles.grid}
            />
          ))}
          <polygon
            points={`0,${height} ${coordinates} ${width},${height}`}
            className={styles.area}
          />
          <polyline points={coordinates} className={styles.line} />
        </svg>
      </div>
      <div className={styles.labels}>
        {labels.map((point) => (
          <span key={point.label}>{point.label}</span>
        ))}
      </div>
    </div>
  );
}
