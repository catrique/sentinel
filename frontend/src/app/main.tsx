import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { BrowserRouter } from 'react-router-dom';
import { environment } from '../environments/environment';
import App from './App/App';
import './global.css';

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('Elemento raiz da aplicação não encontrado.');
}

createRoot(rootElement).render(
  <StrictMode>
    <BrowserRouter basename={environment.routerBasePath}>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
