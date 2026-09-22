import { ArrowDown, ArrowUp, ArrowUpDown, Timer } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatBytes } from '../../../../shared/formatters/format-bytes';
import { SLOW_REQUEST_THRESHOLD_MS } from '../../helpers/filter-requests';
import { formatRequestLatency, formatRequestTime, formatRequestTimestamp } from '../../helpers/format-request';
import type { RequestSort, RequestSortField } from '../../models/request-explorer.model';
import type { RecentRequest } from '../../queries/get-recent-requests/get-recent-requests.model';
import { RequestStatusBadge } from '../RequestStatusBadge/RequestStatusBadge';
import styles from './RequestTable.module.css';

const columns: readonly { field: RequestSortField; label: string; numeric?: boolean }[] = [
  { field: 'timestamp', label: 'Horário' },
  { field: 'application', label: 'Sistema' },
  { field: 'ip', label: 'IP' },
  { field: 'method', label: 'Método' },
  { field: 'path', label: 'Endpoint' },
  { field: 'status', label: 'Status' },
  { field: 'latency_ms', label: 'Latência', numeric: true },
  { field: 'bytes_sent', label: 'Tamanho', numeric: true },
];

interface RequestTableProps {
  records: readonly RecentRequest[];
  sort: RequestSort;
  onSort: (field: RequestSortField) => void;
  page: number;
}

export function RequestTable({ records, sort, onSort, page }: RequestTableProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  useEffect(() => { if (scrollRef.current) scrollRef.current.scrollTop = 0; }, [page, sort]);

  return (
    <div ref={scrollRef} className={styles.scroll} role='region' aria-label='Tabela de requisições recentes' tabIndex={0}>
      <table className={styles.table}>
        <caption>Requisições recentes. Ative os cabeçalhos para alternar a ordenação.</caption>
        <thead>
          <tr>
            {columns.map((column) => {
              const active = sort.field === column.field;
              const ascending = active && sort.direction === 'asc';
              const Icon = active ? (ascending ? ArrowUp : ArrowDown) : ArrowUpDown;
              return (
                <th key={column.field} scope='col' aria-sort={active ? (ascending ? 'ascending' : 'descending') : 'none'}
                  className={column.numeric ? styles.numeric : undefined}>
                  <button type='button' onClick={() => onSort(column.field)}
                    aria-label={'Ordenar por ' + column.label + ' em ordem ' + (ascending ? 'decrescente' : 'crescente')}>
                    {column.label}<Icon size={13} aria-hidden='true' />
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {records.map((row, index) => (
            <tr key={[row.timestamp, row.ip, row.method, row.path, row.status, index].join('|')}>
              <td><time dateTime={row.timestamp} title={formatRequestTimestamp(row.timestamp)}>{formatRequestTime(row.timestamp)}</time></td>
              <td><span className={styles.application} title={row.application}>{row.application}</span></td>
              <td><code>{row.ip ?? '—'}</code></td>
              <td><StatusBadge tone='neutral' dot={false}>{row.method}</StatusBadge></td>
              <td><code className={styles.endpoint} title={row.path}>{row.path}</code></td>
              <td><RequestStatusBadge status={row.status} /></td>
              <td className={styles.numeric}>
                <span className={styles.latency + ' ' + (row.latency_ms > 1000 ? styles.slow : row.latency_ms >= 300 ? styles.attention : '')}
                  title={'Latência: ' + row.latency_ms + ' ms · Upstream: ' + (row.upstream_latency_ms === null ? 'indisponível' : formatRequestLatency(row.upstream_latency_ms))}>
                  {row.latency_ms >= SLOW_REQUEST_THRESHOLD_MS && <Timer size={12} aria-label='Requisição lenta' />}
                  {formatRequestLatency(row.latency_ms)}
                </span>
              </td>
              <td className={styles.numeric} title={row.bytes_sent + ' bytes'}>{formatBytes(row.bytes_sent)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
