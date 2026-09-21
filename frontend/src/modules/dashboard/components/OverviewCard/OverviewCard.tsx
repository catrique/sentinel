import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { OverviewSummary } from '../../models/dashboard.model';
import styles from './OverviewCard.module.css';

export function OverviewCard({
  title,
  path,
  value,
  unit,
  description,
  rows,
}: OverviewSummary) {
  return (
    <section className={styles.card} aria-label={title}>
      <header>
        <h2>{title}</h2>
        <Link to={path} aria-label={`Ver ${title.toLocaleLowerCase('pt-BR')}`}>
          <ArrowUpRight size={17} />
        </Link>
      </header>
      <p className={styles.value}>
        {value}
        <span>{unit}</span>
      </p>
      <p className={styles.description}>{description}</p>
      <dl className={styles.stats}>
        {rows.map((row) => (
          <div key={row.label}>
            <dt>{row.label}</dt>
            <dd className={styles[row.tone]}>{row.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
