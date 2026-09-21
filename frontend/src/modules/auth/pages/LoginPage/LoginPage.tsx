import { LockKeyhole, ShieldCheck } from 'lucide-react';
import { useEffect } from 'react';
import { LoginForm } from '../../components/LoginForm/LoginForm';
import styles from './LoginPage.module.css';

export function LoginPage({
  error,
  onAuthenticated,
}: {
  error: string;
  onAuthenticated: () => void;
}) {
  useEffect(() => {
    document.title = 'Entrar · Sentinel';
  }, []);
  return (
    <main className={styles.page}>
      <section className={styles.card} aria-labelledby='login-title'>
        <div className={styles.brand}>
          <ShieldCheck size={26} aria-hidden='true' />
          <span>SENTINEL</span>
        </div>
        <header className={styles.header}>
          <p className={styles.eyebrow}>CONTROLE. VISIBILIDADE. CONFIANÇA.</p>
          <h1 id='login-title'>Sua operação, sob controle.</h1>
          <p>Observabilidade e segurança</p>
        </header>
        <LoginForm initialError={error} onAuthenticated={onAuthenticated} />
        <p className={styles.restricted}>
          <LockKeyhole size={13} aria-hidden='true' /> Ambiente restrito ·
          acesso autorizado
        </p>
      </section>
      <footer className={styles.footer}>
        SENTINEL
        <span>Visibilidade para cada camada da sua infraestrutura.</span>
      </footer>
    </main>
  );
}
