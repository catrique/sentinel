import { useCallback, useState } from 'react';

import { LoginForm } from '../modules/auth/components/LoginForm/LoginForm';
import { authService } from '../modules/auth/services/auth.service';
import { StatusView } from '../modules/status/components/StatusView/StatusView';
import styles from './App.module.css';

export default function App() {
  const [authenticated, setAuthenticated] = useState(() =>
    authService.isAuthenticated(),
  );
  const [sessionError, setSessionError] = useState('');

  const handleAuthenticated = useCallback(() => {
    setSessionError('');
    setAuthenticated(true);
  }, []);

  const handleLogout = useCallback(() => {
    authService.endSession();
    setSessionError('');
    setAuthenticated(false);
  }, []);

  const handleSessionExpired = useCallback((message: string) => {
    setSessionError(message);
    setAuthenticated(false);
  }, []);

  return (
    <main className={styles.page}>
      <section className={styles.panel} aria-labelledby='sentinel-title'>
        <h1 id='sentinel-title'>Sentinel</h1>

        {authenticated ? (
          <StatusView
            onLogout={handleLogout}
            onSessionExpired={handleSessionExpired}
          />
        ) : (
          <LoginForm
            initialError={sessionError}
            onAuthenticated={handleAuthenticated}
          />
        )}
      </section>
    </main>
  );
}
