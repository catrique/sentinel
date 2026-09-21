import { useEffect, useState } from 'react';

import { fetchStatus, login } from './services/api.js';
import { clearToken, getToken, setToken } from './services/token.js';

function App() {
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(Boolean(getToken()));

  const showLogin = (errorMessage = '') => {
    clearToken();
    setMessage('');
    setError(errorMessage);
    setLoading(false);
  };

  const loadStatus = async () => {
    try {
      const data = await fetchStatus();
      setMessage(data.message);
      setError('');
    } catch (requestError) {
      showLogin(requestError.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (getToken()) {
      loadStatus();
    }
  }, []);

  const handleLogin = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError('');

    const form = new FormData(event.currentTarget);

    try {
      const data = await login(form.get('username'), form.get('password'));
      setToken(data.access_token);
      await loadStatus();
    } catch (requestError) {
      showLogin(requestError.message);
    }
  };

  const handleLogout = () => showLogin();

  return (
    <main className='page'>
      <section className='panel' aria-labelledby='sentinel-title'>
        <h1 id='sentinel-title'>Sentinel</h1>

        {message ? (
          <div className='status-view'>
            <p className='status-message'>{message}</p>
            <button type='button' onClick={handleLogout}>
              Sair
            </button>
          </div>
        ) : (
          <form onSubmit={handleLogin}>
            <label htmlFor='username'>Usuário</label>
            <input id='username' name='username' autoComplete='username' required />

            <label htmlFor='password'>Senha</label>
            <input
              id='password'
              name='password'
              type='password'
              autoComplete='current-password'
              required
            />

            {error && (
              <p className='error' role='alert'>
                {error}
              </p>
            )}

            <button type='submit' disabled={loading}>
              {loading ? 'Entrando...' : 'Entrar'}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}

export default App;
