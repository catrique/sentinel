import { ArrowDown, ArrowUp } from 'lucide-react';

import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatRate } from '../../helpers/format-server-metric';
import type { ServerNetworkInterface } from '../../queries/get-network-interfaces/get-network-interfaces.model';
import styles from './NetworkInterfaceCard.module.css';

function formatSpeed(speed: number | null): string {
  if (speed === null || speed === 0) return '—';
  return speed >= 1000 ? `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(speed / 1000)} Gbps` : `${speed} Mbps`;
}

export function NetworkInterfaceCard({ networkInterface }: { networkInterface: ServerNetworkInterface }) {
  const errors = networkInterface.errors_in + networkInterface.errors_out;
  const drops = networkInterface.drops_in + networkInterface.drops_out;
  return (
    <article className={styles.card}>
      <header><div><h3>{networkInterface.name}</h3>{networkInterface.is_loopback && <span>Loopback</span>}</div><StatusBadge tone={networkInterface.is_up === true ? 'success' : networkInterface.is_up === false ? 'warning' : 'neutral'}>{networkInterface.is_up === true ? 'UP' : networkInterface.is_up === false ? 'DOWN' : '—'}</StatusBadge></header>
      <div className={styles.rates}><span><ArrowDown size={14} />{formatRate(networkInterface.download_bytes_per_second)}</span><span><ArrowUp size={14} />{formatRate(networkInterface.upload_bytes_per_second)}</span></div>
      <dl><div><dt>Velocidade</dt><dd>{formatSpeed(networkInterface.speed_mbps)}</dd></div><div><dt>MTU</dt><dd>{networkInterface.mtu ?? '—'}</dd></div><div><dt>Erros</dt><dd>{errors}</dd></div><div><dt>Drops</dt><dd>{drops}</dd></div></dl>
    </article>
  );
}
