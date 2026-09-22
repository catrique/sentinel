import { useId } from 'react';

import type { RequestTimeseriesBucket } from '../../queries/get-requests-timeseries/get-requests-timeseries.model';
import styles from './RequestTrafficChart.module.css';

function coordinates(
  points: readonly RequestTimeseriesBucket[],
  selector: (point: RequestTimeseriesBucket) => number,
  maximum: number,
  width: number,
  height: number,
): string {
  return points
    .map(
      (point, index) =>
        `${(index * width) / Math.max(points.length - 1, 1)},${height - (selector(point) / maximum) * height}`,
    )
    .join(' ');
}

export function RequestTrafficChart({
  points,
}: {
  points: readonly RequestTimeseriesBucket[];
}) {
  const titleId = useId();
  const width = 960;
  const height = 180;
  const maximum = Math.max(
    ...points.flatMap((point) => [point.requests, point.errors]),
    1,
  );
  const requestPoints = coordinates(
    points,
    (point) => point.requests,
    maximum,
    width,
    height,
  );
  const errorPoints = coordinates(
    points,
    (point) => point.errors,
    maximum,
    width,
    height,
  );
  const labels = points.filter(
    (_, index) => index % Math.max(1, Math.floor(points.length / 6)) === 0,
  );

  return (
    <div className={styles.chart}>
      <div className={styles.legend}>
        <span className={styles.requestsDot} /> Requests
        <span className={styles.errorsDot} /> Erros
        <span className={styles.unit}>eventos por bucket</span>
      </div>
      <div className={styles.plot}>
        <div className={styles.axis}>
          <span>{maximum}</span>
          <span>{Math.round(maximum / 2)}</span>
          <span>0</span>
        </div>
        <svg
          viewBox={`0 0 ${width} ${height}`}
          preserveAspectRatio='none'
          role='img'
          aria-labelledby={titleId}
        >
          <title id={titleId}>Volume real de requests e erros por período</title>
          {[0, height / 2, height].map((y) => (
            <line
              key={y}
              x1={0}
              y1={y}
              x2={width}
              y2={y}
              className={styles.gridLine}
            />
          ))}
          <polyline points={requestPoints} className={styles.requestsLine} />
          <polyline points={errorPoints} className={styles.errorsLine} />
        </svg>
      </div>
      <div className={styles.labels}>
        {labels.map((point) => (
          <span key={point.timestamp}>
            {new Intl.DateTimeFormat('pt-BR', {
              hour: '2-digit',
              minute: '2-digit',
            }).format(new Date(point.timestamp))}
          </span>
        ))}
      </div>
    </div>
  );
}
