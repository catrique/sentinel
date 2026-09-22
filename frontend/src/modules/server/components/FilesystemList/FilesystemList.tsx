import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { formatBytes } from '../../../../shared/formatters/format-bytes';
import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import type { ServerFilesystem } from '../../queries/get-filesystems/get-filesystems.model';
import styles from './FilesystemList.module.css';

export function FilesystemList({ filesystems, error }: { filesystems: ServerFilesystem[] | null; error: string | null }) {
  return (
    <section className={styles.panel} aria-labelledby='filesystems-title'>
      <header><div><h2 id='filesystems-title'>Armazenamento</h2><p>Filesystems montados e acessÃ­veis</p></div><span>cache de 30 s</span></header>
      {error && <p className={styles.error}>{error}</p>}
      {filesystems === null ? <LoadingState message='Coletando filesystems...' /> : filesystems.length === 0 ? (
        <p className={styles.empty}>Nenhum filesystem acessÃ­vel foi encontrado.</p>
      ) : (
        <div className={styles.list}>
          {filesystems.map((filesystem) => (
            <article key={`${filesystem.device}:${filesystem.mountpoint}`}>
              <div className={styles.heading}><div><strong>{filesystem.mountpoint}</strong><span>{filesystem.device} Â· {filesystem.filesystem_type}</span></div><b>{formatPercentage(filesystem.percent)}</b></div>
              <meter min={0} max={100} value={filesystem.percent} aria-label={`${filesystem.mountpoint}: ${formatPercentage(filesystem.percent)}`} />
              <p>{formatBytes(filesystem.used_bytes)} usados de {formatBytes(filesystem.total_bytes)} <span>Â· {formatBytes(filesystem.free_bytes)} livres</span></p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
