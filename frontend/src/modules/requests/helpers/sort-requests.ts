import type { RequestSort } from '../models/request-explorer.model';
import type { RecentRequest } from '../queries/get-recent-requests/get-recent-requests.model';

const collator = new Intl.Collator('pt-BR', { sensitivity: 'base' });

export function sortRequests(records: readonly RecentRequest[], sort: RequestSort): RecentRequest[] {
  const direction = sort.direction === 'asc' ? 1 : -1;

  return [...records].sort((left, right) => {
    const a = sort.field === 'timestamp' ? Date.parse(left.timestamp) : left[sort.field];
    const b = sort.field === 'timestamp' ? Date.parse(right.timestamp) : right[sort.field];
    // Missing values stay at the end in both directions.
    if (a === null) return b === null ? 0 : 1;
    if (b === null) return -1;
    const comparison = typeof a === 'number' && typeof b === 'number'
      ? a - b
      : collator.compare(String(a), String(b));
    return comparison * direction || Date.parse(right.timestamp) - Date.parse(left.timestamp);
  });
}
