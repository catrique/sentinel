import { clearToken, getToken } from './token.js';

async function request(path, options = {}) {
  const response = await fetch(path, options);

  if (response.status === 401) {
    clearToken();
    throw new Error('Sessão inválida ou expirada.');
  }

  if (!response.ok) {
    throw new Error('Não foi possível comunicar com o Sentinel.');
  }

  return response.json();
}

export function login(username, password) {
  return request('/api/auth/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
}

export function fetchStatus() {
  const token = getToken();

  return request('/api/status', {
    headers: { Authorization: 'Bearer ' + token },
  });
}
