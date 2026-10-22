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
import { useHostContext } from '../../../../core/hosts/HostContext';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { formatPercentage } from '../../../../shared/formatters/format-percentage';

export function ServerPage() {
  const { overview, networkHistory, error: overviewError } = useServerOverview();
  const { processes, error: processesError } = useTopProcesses(10);
  const { filesystems, error: filesystemsError } = useFilesystems();
  const { interfaces, error: interfacesError } = useNetworkInterfaces();
  const { selected, snapshot, error: hostError } = useHostContext();

  if (selected?.mode === 'agent') {
    if (!snapshot) return <PageContainer title='Servidor' description='Recursos do host remoto.'>{hostError ? <EmptyState title='Host indisponível' description={hostError} /> : <LoadingState message='Aguardando snapshot do agente…' />}</PageContainer>;
    return <PageContainer title='Servidor' description={`Recursos reportados por ${snapshot.hostname}.`}>
      <MetricGrid metrics={[
        { label: 'CPU', value: formatPercentage(snapshot.system.cpu_percent), description: 'Amostra mais recente do agente' },
        { label: 'RAM', value: formatPercentage(snapshot.system.memory_percent), description: 'Percentual reportado pelo agente' },
      ]} />
      <EmptyState title='Snapshot remoto resumido' description='Armazenamento, swap, rede e processos não são enviados pelo contrato atual do agente.' />
    </PageContainer>;
  }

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
      <div className={styles.memory}>
        <MemoryDetails memory={overview.memory} />
        <SwapUsage swap={overview.swap} />
      </div>
      <div className={styles.details}>
        <NetworkMetrics network={overview.network} history={networkHistory} />
      </div>
      <FilesystemList filesystems={filesystems} error={filesystemsError} />
      <ProcessTable processes={processes} error={processesError} />
      <details className={styles.advanced}><summary>Informações avançadas do host</summary>
        <CpuCoreUsage cpu={overview.cpu} />
        <div className={styles.details}><LoadAverage load={overview.load} logicalCores={overview.cpu.logical_cores} /><DiskIO diskIO={overview.disk_io} /></div>
        <NetworkInterfaceList interfaces={interfaces} error={interfacesError} />
      </details>
    </PageContainer>
  );
}
