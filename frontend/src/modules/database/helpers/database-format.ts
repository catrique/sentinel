import type { DatabaseQueryDigestItem } from '../queries/get-database-query-digests/get-database-query-digests.model';
import { formatDateTime } from '../../../shared/formatters/format-date-time.ts';

export function formatSqlDuration(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return '—';
  const seconds = Math.abs(value) >= 1_000;
  const amount = seconds ? value / 1_000 : value;
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: seconds ? 6 : 3 }).format(amount)} ${seconds ? 's' : 'ms'}`;
}

export function formatSqlDateTime(value: string): string {
  return formatDateTime(value);
}

export function formatSqlTime(value: string): string {
  return formatDateTime(value, { dateStyle: undefined, timeStyle: 'short' });
}

export function sqlOrigin(item: DatabaseQueryDigestItem) {
  const application = item.source_application ?? (item.origin === 'sentinel' ? 'Sentinel' : null);
  const method = item.source_identification_method === 'query_signature' ? 'Assinatura SQL'
    : item.source_identification_method === 'not_identified' ? 'Sem evidência suficiente'
      : item.source_identification_method === 'connection' ? 'Conexão'
        : item.source_identification_method === 'endpoint' ? 'Endpoint'
      : item.source_identification_method.replaceAll('_', ' ');
  const confidence = { high: 'alta', medium: 'média', low: 'baixa', none: 'não atribuída' }[item.source_confidence];
  const confirmed = Boolean(application && item.source_confidence === 'high' && item.source_identification_method !== 'query_signature');
  const probable = Boolean(application && !confirmed && item.source_confidence !== 'none');
  const status = confirmed ? 'confirmada' : probable ? 'provável' : 'não confirmada';
  const label = confirmed ? `Origem confirmada: ${application}` : probable ? `Origem provável: ${application}` : 'Origem não confirmada';
  const explanation = item.source_identification_method === 'query_signature'
    ? 'Classificação heurística por assinatura SQL; a origem não foi confirmada por conexão, endpoint ou rastreamento da aplicação.'
    : confirmed ? 'Origem atribuída pela evidência informada na identificação.'
      : probable ? 'Origem sugerida pela evidência disponível, sem confirmação direta.'
        : 'Não há evidência suficiente para atribuir a consulta a uma aplicação específica.';
  return { application, method, confidence, status, label, explanation, tone: confirmed ? 'success' : probable ? 'warning' : 'neutral' } as const;
}

export function sqlEndpointExplanation(endpoint: string | null): string {
  return endpoint && endpoint !== 'Não identificado'
    ? `Endpoint informado: ${endpoint}`
    : 'O endpoint HTTP de origem só pode ser identificado quando a aplicação fornece instrumentação específica. O Sentinel não atribui endpoint apenas por coincidência de horário.';
}

export function sortSqlDigests(items: DatabaseQueryDigestItem[], sort: 'average_ms' | 'total_ms' | 'executions', direction: 'asc' | 'desc'): DatabaseQueryDigestItem[] {
  const value = (item: DatabaseQueryDigestItem) => sort === 'executions' ? item.executions : item.timing[sort];
  return [...items].sort((a, b) => ((value(a) ?? 0) - (value(b) ?? 0)) * (direction === 'desc' ? -1 : 1)).slice(0, 10);
}

export function formatBytes(value: number | null): string {
  if (value === null) return '—';
  if (value < 1024) return `${value} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let amount = value / 1024;
  let unit = units[0];
  for (let index = 1; index < units.length && amount >= 1024; index += 1) {
    amount /= 1024;
    unit = units[index];
  }
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(amount)} ${unit}`;
}

export function formatRate(value: number | null): string {
  return value === null
    ? '—'
    : new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(value);
}

export function formatUptime(seconds: number | null): string {
  if (seconds === null) return '—';
  const days = Math.floor(seconds / 86_400);
  const hours = Math.floor((seconds % 86_400) / 3_600);
  return days ? `${days}d ${hours}h` : `${hours}h`;
}
