import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import type { ServerNetworkInterface } from '../../queries/get-network-interfaces/get-network-interfaces.model';
import { NetworkInterfaceCard } from '../NetworkInterfaceCard/NetworkInterfaceCard';
import styles from './NetworkInterfaceList.module.css';

export function NetworkInterfaceList({ interfaces, error }: { interfaces: ServerNetworkInterface[] | null; error: string | null }) {
  const ordered = interfaces ? [...interfaces].sort((a, b) => Number(a.is_loopback) - Number(b.is_loopback)) : null;
  return (
    <section className={styles.panel} aria-labelledby='interfaces-title'>
      <header><div><h2 id='interfaces-title'>Interfaces de rede</h2><p>Tráfego, estado e erros por interface</p></div><span>stats em cache por 10 s</span></header>
      {error && <p className={styles.error}>{error}</p>}
      {ordered === null ? <LoadingState message='Coletando interfaces...' /> : <div className={styles.grid}>{ordered.map((networkInterface) => <NetworkInterfaceCard key={networkInterface.name} networkInterface={networkInterface} />)}</div>}
    </section>
  );
}
