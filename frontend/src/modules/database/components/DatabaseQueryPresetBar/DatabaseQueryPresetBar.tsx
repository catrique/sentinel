import type { DatabaseQueryDigestParameters } from '../../queries/get-database-query-digests/get-database-query-digests.model';
import styles from '../DatabaseExplorer/DatabaseExplorer.module.css';

const presets: { label: string; sort: NonNullable<DatabaseQueryDigestParameters['sort']> }[] = [
  { label: 'Mais executadas', sort: 'executions' },
  { label: 'Mais lentas', sort: 'average_ms' },
  { label: 'Maior tempo total', sort: 'total_ms' },
  { label: 'Mais linhas examinadas', sort: 'rows_examined' },
  { label: 'Mais erros', sort: 'errors' },
  { label: 'Mais recentes', sort: 'last_seen' },
];

export function DatabaseQueryPresetBar({ current, onSelect }: {
  current: DatabaseQueryDigestParameters['sort'];
  onSelect: (sort: NonNullable<DatabaseQueryDigestParameters['sort']>) => void;
}) {
  return <div className={styles.presets} aria-label='Ordenações rápidas'>
    {presets.map((preset) => <button type='button' key={preset.sort} aria-pressed={current === preset.sort} onClick={() => onSelect(preset.sort)}>{preset.label}</button>)}
  </div>;
}
