import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { CpuCoreUsage } from '../../components/CpuCoreUsage/CpuCoreUsage';
import { LoadAverage } from '../../components/LoadAverage/LoadAverage';
import { NetworkMetrics } from '../../components/NetworkMetrics/NetworkMetrics';
import { ProcessTable } from '../../components/ProcessTable/ProcessTable';
import { ResourceUsage } from '../../components/ResourceUsage/ResourceUsage';
import { ServerIdentity } from '../../components/ServerIdentity/ServerIdentity';
import { useServerOverview } from '../../hooks/use-server-overview';
import { useTopProcesses } from '../../hooks/use-top-processes';
import styles from './ServerPage.module.css';

export function ServerPage() {
  const { overview, error: overviewError } = useServerOverview();
  const { processes, error: processesError } = useTopProcesses(10);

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
      <ResourceUsage overview={overview} />
      <CpuCoreUsage cpu={overview.cpu} />
      <div className={styles.details}>
        <LoadAverage load={overview.load} />
        <NetworkMetrics network={overview.network} />
      </div>
      <ProcessTable processes={processes} error={processesError} />
    </PageContainer>
  );
}
