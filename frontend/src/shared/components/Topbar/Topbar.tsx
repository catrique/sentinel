import { Menu, Server } from 'lucide-react';
import { useServerOverview } from '../../../modules/server/hooks/use-server-overview';
import { StatusBadge } from '../StatusBadge/StatusBadge';
import { useHostContext } from '../../../core/hosts/HostContext';
import styles from './Topbar.module.css';

export function Topbar({
  title,
  onMenu,
  menuOpen,
}: {
  title: string;
  onMenu: () => void;
  menuOpen: boolean;
}) {
  const { overview, error } = useServerOverview();
  const { hosts, selected, selectHost } = useHostContext();
  return (
    <header className={styles.bar}>
      <div className={styles.breadcrumb}>
        <button
          className={styles.menu}
          onClick={onMenu}
          aria-label='Abrir menu'
          aria-expanded={menuOpen}
          aria-controls='sentinel-navigation'
        >
          <Menu size={20} />
        </button>
        <span>Workspace</span>
        <span className={styles.separator}>/</span>
        <strong>{title}</strong>
      </div>
      <div className={styles.context}>
        {hosts.length > 1 ? (
          <label className={styles.hostSelect}>
            <Server size={13} aria-hidden='true' />
            <span className={styles.srOnly}>Servidor monitorado</span>
            <select value={selected?.id ?? ''} onChange={(event) => selectHost(event.target.value)}>
              {hosts.map((host) => <option value={host.id} key={host.id}>{host.hostname}</option>)}
            </select>
          </label>
        ) : (
          <span className={styles.node} title='Host monitorado'>
            <Server size={13} aria-hidden='true' />
            {selected?.hostname ?? overview?.hostname ?? 'Host desconhecido'}
          </span>
        )}
        {selected?.mode !== 'agent' && <StatusBadge tone={overview && !error ? 'success' : 'neutral'}>
          {overview && !error ? 'Coleta ativa' : 'Coleta indisponível'}
        </StatusBadge>}
      </div>
    </header>
  );
}
