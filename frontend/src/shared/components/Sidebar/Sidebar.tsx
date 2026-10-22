import { LogOut, ShieldCheck, X } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { navigationGroups } from '../../navigation/navigation';
import { StatusBadge } from '../StatusBadge/StatusBadge';
import styles from './Sidebar.module.css';

interface SidebarProps {
  open: boolean;
  onClose: () => void;
  onLogout: () => void;
  apiMessage: string;
}
export function Sidebar({ open, onClose, onLogout, apiMessage }: SidebarProps) {
  const closeButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (open) closeButton.current?.focus();
  }, [open]);

  return (
    <aside
      id='sentinel-navigation'
      className={`${styles.sidebar} ${open ? styles.open : ''}`}
    >
      <div className={styles.brandRow}>
        <Link to='/' className={styles.brand} onClick={onClose}>
          <ShieldCheck size={25} aria-hidden='true' />
          <span>SENTINEL</span>
        </Link>
        <button
          ref={closeButton}
          className={styles.close}
          onClick={onClose}
          aria-label='Fechar menu'
        >
          <X size={18} />
        </button>
      </div>
      <div className={styles.workspace}>
        <span className={styles.workspaceIcon}>S</span>
        <div>
          Visão geral<small>Centro de operações</small>
        </div>
      </div>
      <nav aria-label='Navegação principal' className={styles.nav}>
        {navigationGroups.map((group) => (
          <div className={styles.group} key={group.label}>
            <p>{group.label}</p>
            {group.items.map(({ path, label, icon: Icon }) => (
              <NavLink
                key={path}
                to={path}
                end={path === '/'}
                onClick={onClose}
                className={({ isActive }) =>
                  `${styles.link} ${isActive ? styles.active : ''}`
                }
              >
                <Icon size={17} strokeWidth={1.6} aria-hidden='true' />
                {label}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <footer className={styles.footer}>
        <div className={styles.api} title={apiMessage}>
          <span>Acesso ao Sentinel</span>
          <StatusBadge tone='success'>Sessão ativa</StatusBadge>
        </div>
        <p className={styles.checked}>Conexão validada nesta sessão</p>
        <button className={styles.logout} onClick={onLogout}>
          <LogOut size={16} aria-hidden='true' />
          Sair
        </button>
      </footer>
    </aside>
  );
}
