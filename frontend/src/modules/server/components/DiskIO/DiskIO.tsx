import { ArrowDownToLine, ArrowUpFromLine } from 'lucide-react';

import { formatOptionalBytes, formatOperations, formatRate } from '../../helpers/format-server-metric';
import type { ServerDiskIOMetrics } from '../../queries/get-server-overview/get-server-overview.model';
import styles from './DiskIO.module.css';

export function DiskIO({ diskIO }: { diskIO: ServerDiskIOMetrics | null }) {
  if (diskIO === null) {
    return <section className={styles.panel}><header><h2>Disk I/O</h2><p>MÃ©trica indisponÃ­vel</p></header></section>;
  }
  const devices = [...diskIO.devices]
    .sort((a, b) => (b.read_bytes_total + b.write_bytes_total) - (a.read_bytes_total + a.write_bytes_total))
    .slice(0, 8);

  return (
    <section className={styles.panel} aria-labelledby='disk-io-title'>
      <header><div><h2 id='disk-io-title'>Disk I/O</h2><p>Taxas do sampler e contadores acumulados</p></div></header>
      <div className={styles.summary}>
        <article><ArrowDownToLine size={16} /><div><span>Leitura atual</span><strong>{formatRate(diskIO.read_bytes_per_second)}</strong><small>{formatOperations(diskIO.reads_per_second)}</small></div></article>
        <article><ArrowUpFromLine size={16} /><div><span>Escrita atual</span><strong>{formatRate(diskIO.write_bytes_per_second)}</strong><small>{formatOperations(diskIO.writes_per_second)}</small></div></article>
      </div>
      {devices.length > 0 && <div className={styles.tableWrap}><table><thead><tr><th>Dispositivo</th><th>Leitura</th><th>Escrita</th><th>Total lido</th><th>Total escrito</th></tr></thead><tbody>{devices.map((device) => <tr key={device.name}><td>{device.name}</td><td>{formatRate(device.read_bytes_per_second)}</td><td>{formatRate(device.write_bytes_per_second)}</td><td>{formatOptionalBytes(device.read_bytes_total)}</td><td>{formatOptionalBytes(device.write_bytes_total)}</td></tr>)}</tbody></table></div>}
    </section>
  );
}
