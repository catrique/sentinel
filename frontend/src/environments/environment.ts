import {
  normalizeApiBaseUrl,
  normalizeAppBasePath,
  toRouterBasePath,
} from './configuration';

const appBasePath = normalizeAppBasePath(import.meta.env.VITE_APP_BASE_PATH);

export const environment = {
  appBasePath,
  routerBasePath: toRouterBasePath(appBasePath),
  apiBaseUrl: normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL),
} as const;
