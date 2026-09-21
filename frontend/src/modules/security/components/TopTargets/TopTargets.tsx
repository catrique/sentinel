import type { SecurityTarget } from '../../models/security.model';
import styles from './TopTargets.module.css';

export function TopTargets({
  targets,
}: {
  targets: readonly SecurityTarget[];
}) {
  const max = Math.max(...targets.map((target) => target.attempts), 1);
  return (
    <ol className={styles.targets}>
      {targets.map((target, index) => (
        <li key={target.path}>
          <div>
            <span className={styles.rank}>
              {String(index + 1).padStart(2, '0')}
            </span>
            <code>{target.path}</code>
            <span className={styles.count}>
              {target.attempts}
              <small>tentativas</small>
            </span>
          </div>
          <meter
            min={0}
            max={max}
            value={target.attempts}
            aria-label={`${target.path}: ${target.attempts} tentativas demonstrativas`}
          />
        </li>
      ))}
    </ol>
  );
}
