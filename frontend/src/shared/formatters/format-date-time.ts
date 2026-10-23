export function formatDateTime(value: string, options: Intl.DateTimeFormatOptions = {}): string {
  if (!/(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)) return '—';
  const instant = new Date(value);
  if (Number.isNaN(instant.getTime())) return '—';
  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'medium',
    timeZone: 'America/Sao_Paulo',
    ...options,
  }).format(instant);
}
