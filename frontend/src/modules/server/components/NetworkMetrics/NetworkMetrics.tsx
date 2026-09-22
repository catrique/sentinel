import { ArrowDown, ArrowUp } from 'lucide-react';

import { formatBytes } from '../../../../shared/formatters/format-bytes';
import { formatBytesPerSecond } from '../../../../shared/formatters/format-bytes-per-second';
import type { NetworkHistorySample } from '../../helpers/append-network-history';
import type { ServerNetworkMetrics } from '../../queries/get-server-overview/get-server-overview.model';
import { NetworkTrafficChart } from '../NetworkTrafficChart/NetworkTrafficChart';
import styles from './NetworkMetrics.module.css';

export function NetworkMetrics({
  network,
  history,
}: {
  network: ServerNetworkMetrics;
  history: NetworkHistorySample[];
}) {
  const metrics = [
    {
      label: 'Recebido',
      value: formatBytes(network.bytes_received),
      detail: `${new Intl.NumberFormat('pt-BR').format(network.packets_received)} pacotes`,
      icon: ArrowDown,
    },
    {
      label: 'Enviado',
      value: formatBytes(network.bytes_sent),
      detail: `${new Intl.NumberFormat('pt-BR').format(network.packets_sent)} pacotes`,
      icon: ArrowUp,
    },
    {
      label: 'Download atual',
      value: formatBytesPerSecond(network.download_bytes_per_second),
      detail: 'Calculado pelo sampler',
      icon: ArrowDown,
    },
    {
      label: 'Upload atual',
      value: formatBytesPerSecond(network.upload_bytes_per_second),
      detail: 'Calculado pelo sampler',
      icon: ArrowUp,
    },
  ];

  return (
    <section className={styles.panel} aria-labelledby='network-title'>
      <header>
        <h2 id='network-title'>Rede</h2>
        <p>Contadores do host e taxas entre amostras</p>
      </header>
      <div className={styles.grid}>
        {metrics.map(({ label, value, detail, icon: Icon }) => (
          <article key={label}>
            <span className={styles.icon}>
              <Icon size={15} aria-hidden='true' />
            </span>
            <div>
              <p>{label}</p>
              <strong>{value}</strong>
              <small>{detail}</small>
            </div>
          </article>
        ))}
      </div>
      <NetworkTrafficChart history={history} />
    </section>
  );
}
