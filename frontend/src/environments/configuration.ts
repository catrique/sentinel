export const frontendDefaults = {
  appBasePath: '/sentinel/',
  apiBaseUrl: '/sentinel-api/api',
} as const;

export const developmentApiProxy = {
  publicPath: '/sentinel-api',
  target: 'http://127.0.0.1:9000',
} as const;

export function normalizeAppBasePath(value?: string): string {
  const configuredPath = value?.trim() || frontendDefaults.appBasePath;
  const absolutePath = configuredPath.startsWith('/')
    ? configuredPath
    : `/${configuredPath}`;

  return absolutePath.endsWith('/') ? absolutePath : `${absolutePath}/`;
}

export function normalizeApiBaseUrl(value?: string): string {
  const configuredUrl = value?.trim() || frontendDefaults.apiBaseUrl;
  return configuredUrl === '/' ? '' : configuredUrl.replace(/\/+$/, '');
}

export function toRouterBasePath(appBasePath: string): string {
  const normalizedPath = normalizeAppBasePath(appBasePath);
  return normalizedPath === '/' ? '/' : normalizedPath.slice(0, -1);
}
