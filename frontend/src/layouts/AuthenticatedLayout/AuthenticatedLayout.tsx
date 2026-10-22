import { useEffect, useRef, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from '../../shared/components/Sidebar/Sidebar';
import { Topbar } from '../../shared/components/Topbar/Topbar';
import { pageTitle } from '../../shared/navigation/navigation';
import styles from './AuthenticatedLayout.module.css';
import { HostProvider } from '../../core/hosts/HostContext';

export function AuthenticatedLayout({
  onLogout,
  apiMessage,
}: {
  onLogout: () => void;
  apiMessage: string;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();
  const title = pageTitle(pathname);
  const mainRef = useRef<HTMLElement>(null);

  useEffect(() => {
    document.title = `${title} · Sentinel`;
    mainRef.current?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: 'instant' });
  }, [pathname, title]);

  useEffect(() => {
    if (!menuOpen) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMenuOpen(false);
        document
          .querySelector<HTMLButtonElement>(
            '[aria-controls="sentinel-navigation"]',
          )
          ?.focus();
      }
    };
    document.addEventListener('keydown', close);
    return () => document.removeEventListener('keydown', close);
  }, [menuOpen]);

  return (
    <div className={styles.layout}>
      <a className={styles.skip} href='#main-content'>
        Ir para o conteúdo
      </a>
      <Sidebar
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
        onLogout={onLogout}
        apiMessage={apiMessage}
      />
      {menuOpen && (
        <button
          className={styles.overlay}
          aria-label='Fechar navegação'
          onClick={() => setMenuOpen(false)}
        />
      )}
      <div className={styles.body}>
        <HostProvider>
          <Topbar
            title={title}
            onMenu={() => setMenuOpen((open) => !open)}
            menuOpen={menuOpen}
          />
          <main id='main-content' ref={mainRef} tabIndex={-1}>
            <Outlet />
          </main>
        </HostProvider>
      </div>
    </div>
  );
}
