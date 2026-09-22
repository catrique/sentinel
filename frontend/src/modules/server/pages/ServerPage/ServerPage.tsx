import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { CpuCoreUsage } from '../../components/CpuCoreUsage/CpuCoreUsage';
import { DiskIO } from '../../components/DiskIO/DiskIO';
import { FilesystemList } from '../../components/FilesystemList/FilesystemList';
import { LoadAverage } from '../../components/LoadAverage/LoadAverage';
import { MemoryDetails } from '../../components/MemoryDetails/MemoryDetails';
import { NetworkMetrics } from '../../components/NetworkMetrics/NetworkMetrics';
import { NetworkInterfaceList } from '../../components/NetworkInterfaceList/NetworkInterfaceList';
import { ProcessTable } from '../../components/ProcessTable/ProcessTable';
import { ServerIdentity } from '../../components/ServerIdentity/ServerIdentity';
import { SwapUsage } from '../../components/SwapUsage/SwapUsage';
import { useFilesystems } from '../../hooks/use-filesystems';
import { useNetworkInterfaces } from '../../hooks/use-network-interfaces';
import { useServerOverview } from '../../hooks/use-server-overview';
import { useTopProcesses } from '../../hooks/use-top-processes';
import styles from './ServerPage.module.css';

export function ServerPage() {
  const { overview, networkHistory, error: overviewError } = useServerOverview();
  const { processes, error: processesError } = useTopProcesses(10);
  const { filesystems, error: filesystemsError } = useFilesystems();
  const { interfaces, error: interfacesError } = useNetworkInterfaces();

  if (!overview) {
    return (
      <PageContainer
        title='Servidor'
        description='Recursos, rede e processos do host onde o Sentinel está operando.'
        footer={{
          primary: 'Métricas atuais do host',
          secondary: 'Sentinel / Tempo real',
        }}
      >
        {overviewError ? (
          <EmptyState
            title='Métricas temporariamente indisponíveis'
            description={overviewError}
          />
        ) : (
          <LoadingState message='Coletando métricas do servidor...' />
        )}
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title='Servidor'
      description='Recursos, rede e processos do host onde o Sentinel está operando.'
      action={
        <StatusBadge tone={overviewError ? 'warning' : 'success'}>
          {overviewError ? 'Atualização pendente' : 'Online'}
        </StatusBadge>
      }
      footer={{
        primary: 'Métricas atuais do host · atualização automática',
        secondary: 'Sentinel / Tempo real',
      }}
    >
      {overviewError && <p className={styles.error}>{overviewError}</p>}
      <ServerIdentity overview={overview} />
      <CpuCoreUsage cpu={overview.cpu} />
      <div className={styles.memory}>
        <MemoryDetails memory={overview.memory} />
        <SwapUsage swap={overview.swap} />
      </div>
      <div className={styles.details}>
        <LoadAverage
          load={overview.load}
          logicalCores={overview.cpu.logical_cores}
        />
        <NetworkMetrics network={overview.network} history={networkHistory} />
      </div>
      <NetworkInterfaceList interfaces={interfaces} error={interfacesError} />
      <FilesystemList filesystems={filesystems} error={filesystemsError} />
      <DiskIO diskIO={overview.disk_io} />
      <ProcessTable processes={processes} error={processesError} />
    </PageContainer>
  );
}
