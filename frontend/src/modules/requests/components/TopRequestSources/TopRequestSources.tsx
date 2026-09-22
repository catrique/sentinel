import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatMs, formatPercent } from '../../../../shared/utils/format';
import type {
  TopRequestApplication,
  TopRequestIp,
} from '../../queries/get-requests-overview/get-requests-overview.model';
import styles from './TopRequestSources.module.css';

const ipColumns: TableColumn<TopRequestIp>[] = [
  { key: 'ip', label: 'IP', render: (row) => <code>{row.ip}</code> },
  { key: 'requests', label: 'Requests', numeric: true, render: (row) => row.requests },
  { key: '4xx', label: '4xx', numeric: true, render: (row) => row['4xx'] },
  { key: '5xx', label: '5xx', numeric: true, render: (row) => row['5xx'] },
  { key: 'last', label: 'Último acesso', render: (row) => formatDateTime(row.last_seen) },
];

const applicationColumns: TableColumn<TopRequestApplication>[] = [
  { key: 'name', label: 'Sistema', render: (row) => row.application_name },
  { key: 'requests', label: 'Requests', numeric: true, render: (row) => row.requests },
  { key: 'p95', label: 'P95', numeric: true, render: (row) => formatMs(row.p95_ms) },
  { key: '4xx', label: '4xx', numeric: true, render: (row) => row['4xx'] },
  { key: '5xx', label: '5xx', numeric: true, render: (row) => row['5xx'] },
  {
    key: 'rate',
    label: 'Erro %',
    numeric: true,
    render: (row) => formatPercent(row.error_rate_percent),
  },
];

export function TopRequestSources({
  ips,
  applications,
}: {
  ips: readonly TopRequestIp[];
  applications: readonly TopRequestApplication[];
}) {
  return (
    <div className={styles.grid}>
      <section>
        <header>
          <h2>Top IPs</h2>
          <p>Origens com maior volume hoje</p>
        </header>
        <DataTable
          columns={ipColumns}
          rows={ips}
          rowKey={(row) => row.ip}
          caption='IPs com maior volume de requisições'
        />
      </section>
      <section>
        <header>
          <h2>Top sistemas</h2>
          <p>Volume, latência e erros por aplicação</p>
        </header>
        <DataTable
          columns={applicationColumns}
          rows={applications}
          rowKey={(row) => row.application_id ?? 'unknown'}
          caption='Sistemas com maior volume de requisições'
        />
      </section>
    </div>
  );
}
