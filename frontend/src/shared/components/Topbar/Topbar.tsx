import { Menu, Server } from 'lucide-react';
import { platformMock } from '../../../environments/platform.mock';
import { StatusBadge } from '../StatusBadge/StatusBadge';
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
        <span className={styles.node} title='Nome demonstrativo do nó'>
          <Server size={13} aria-hidden='true' />
          {platformMock.nodeName}
        </span>
        <span className={styles.environment} title='Ambiente demonstrativo'>
          {platformMock.environment}
          <small>prévia</small>
        </span>
        <StatusBadge tone='success'>Sistema operacional</StatusBadge>
      </div>
    </header>
  );
}
