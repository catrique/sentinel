import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

import {
  developmentApiProxy,
  normalizeAppBasePath,
} from './src/environments/configuration.ts';

export default defineConfig(({ mode }) => {
  const viteEnvironment = loadEnv(mode, process.cwd(), 'VITE_');

  return {
    base: normalizeAppBasePath(viteEnvironment.VITE_APP_BASE_PATH),
    plugins: [react()],
    server: {
      proxy: {
        [developmentApiProxy.publicPath]: {
          target: developmentApiProxy.target,
          changeOrigin: true,
          rewrite: (path) =>
            path.slice(developmentApiProxy.publicPath.length) || '/',
        },
      },
    },
  };
});
