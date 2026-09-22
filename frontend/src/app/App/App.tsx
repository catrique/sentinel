import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthenticatedLayout } from '../../layouts/AuthenticatedLayout/AuthenticatedLayout';
import { LoginPage } from '../../modules/auth/pages/LoginPage/LoginPage';
import { useSession } from '../../modules/auth/hooks/use-session';
import { DashboardPage } from '../../modules/dashboard/pages/DashboardPage/DashboardPage';
import { ApplicationsPage } from '../../modules/applications/pages/ApplicationsPage/ApplicationsPage';
import { ApplicationDetailsPage } from '../../modules/applications/pages/ApplicationDetailsPage/ApplicationDetailsPage';
import { RequestsPage } from '../../modules/requests/pages/RequestsPage/RequestsPage';
import { DatabasePage } from '../../modules/database/pages/DatabasePage/DatabasePage';
import { SecurityPage } from '../../modules/security/pages/SecurityPage/SecurityPage';
import { SettingsPage } from '../../modules/settings/pages/SettingsPage/SettingsPage';
import { ServerPage } from '../../modules/server/pages/ServerPage/ServerPage';
import { LoadingState } from '../../shared/components/LoadingState/LoadingState';
import { EmptyState } from '../../shared/components/EmptyState/EmptyState';
import styles from './App.module.css';

export default function App() {
  const { session, validateSession, logout } = useSession();

  if (session.status === 'checking')
    return (
      <main className={styles.session}>
        <LoadingState />
      </main>
    );
  if (session.status === 'unavailable' || session.status === 'forbidden')
    return (
      <main className={styles.session}>
        <EmptyState
          title={
            session.status === 'forbidden'
              ? 'Acesso não autorizado'
              : 'Conexão indisponível'
          }
          description={session.message}
          action={
            <div className={styles.actions}>
              <button onClick={validateSession}>Tentar novamente</button>
              <button onClick={logout}>Voltar ao login</button>
            </div>
          }
        />
      </main>
    );

  if (session.status === 'anonymous')
    return (
      <Routes>
        <Route
          path='/login'
          element={
            <LoginPage
              error={session.message}
              onAuthenticated={validateSession}
            />
          }
        />
        <Route path='*' element={<Navigate to='/login' replace />} />
      </Routes>
    );

  return (
    <Routes>
      <Route path='/login' element={<Navigate to='/' replace />} />
      <Route
        element={
          <AuthenticatedLayout onLogout={logout} apiMessage={session.message} />
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path='applications' element={<ApplicationsPage />} />
        <Route
          path='applications/:applicationId'
          element={<ApplicationDetailsPage />}
        />
        <Route path='requests' element={<RequestsPage />} />
        <Route path='database' element={<DatabasePage />} />
        <Route path='server' element={<ServerPage />} />
        <Route path='security' element={<SecurityPage />} />
        <Route path='settings' element={<SettingsPage />} />
        <Route path='*' element={<Navigate to='/' replace />} />
      </Route>
    </Routes>
  );
}
