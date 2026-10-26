import { useEffect, useRef } from 'react';
import styles from './DailyUsageChart.module.css';

interface DailyUsagePoint {
  day: string;
  popularity_requests: number | null;
  coverage_state: 'complete' | 'partial' | 'none';
  coverage_ratio: number;
}

export function DailyUsageChart({ points }: { points: readonly DailyUsagePoint[] }) {
  const scrollRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const region = scrollRef.current;
    if (!region) return;
    const latestObserved = points.reduce((latest, point, index) =>
      point.coverage_state !== 'none' && point.popularity_requests !== null ? index : latest, -1);
    const latestColumn = latestObserved >= 0 ? region.querySelectorAll<HTMLElement>('[data-chart-column]')[latestObserved] : null;
    const target = latestColumn
      ? latestColumn.offsetLeft + latestColumn.offsetWidth - region.clientWidth
      : region.scrollWidth - region.clientWidth;
    region.scrollLeft = Math.max(0, target);
  }, []);
  const max = Math.max(1, ...points.flatMap((point) => point.popularity_requests === null ? [] : [point.popularity_requests]));
  return <div className={styles.chart}>
    <div className={styles.legend}>
      <span><i className={styles.complete} />Dia completo</span>
      <span><i className={styles.partial} />Coleta parcial</span>
      <span><i className={styles.empty} />Sem requisições</span>
      <span><i className={styles.noCoverage} />Sem cobertura</span>
    </div>
    <div ref={scrollRef} className={styles.scroll} role='region' aria-label='Requisições relevantes por dia; role horizontalmente para ver outras datas' tabIndex={0}>
      <div className={styles.columns} style={{ minWidth: `${Math.max(points.length * 62, 100)}px` }}>
        {points.map((point) => {
          const value = point.popularity_requests;
          const title = value === null
            ? `${point.day}: sem cobertura observada`
            : `${point.day}: ${value.toLocaleString('pt-BR')} requisições · cobertura ${Math.round(point.coverage_ratio * 100)}%`;
          const barHeight = value === null ? 16 : value === 0 ? 2 : Math.max(4, value / max * 126);
          const stateClass = point.coverage_state === 'none' ? styles.noCoverage
            : point.coverage_state === 'partial' ? styles.partial
              : value === 0 ? styles.empty : styles.complete;
          const date = `${point.day.slice(8, 10)}/${point.day.slice(5, 7)}`;
          return <div className={styles.column} data-chart-column key={point.day} title={title} aria-label={title}>
            <span className={styles.value}>{value?.toLocaleString('pt-BR') ?? '—'}</span>
            <div className={styles.track}><i className={stateClass} style={{ height: `${barHeight}px` }} /></div>
            <time dateTime={point.day}>{date}</time>
          </div>;
        })}
      </div>
    </div>
  </div>;
}
