import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { OverviewCard } from '../../components/OverviewCard/OverviewCard';
import { useServerOverview } from '../../../server/hooks/use-server-overview';
import { serverOverviewToDashboardMetrics } from '../../adapters/server-overview-to-dashboard-metrics';
import { dashboardMock } from '../../mocks/dashboard.mock';
import styles from './DashboardPage.module.css';

export function DashboardPage() {
  const { overview, error } = useServerOverview();

  if (!overview) {
    return (
      <PageContainer
        title='Visão geral'
        description='Uma visão unificada da sua infraestrutura e dos seus serviços.'
        footer={{
          primary: 'Recursos do host em tempo real · demais painéis demonstrativos',
          secondary: 'Sentinel / Observabilidade',
        }}
      >
        {error ? (
          <EmptyState
            title='Recursos temporariamente indisponíveis'
            description={error}
          />
        ) : (
          <LoadingState message='Coletando recursos do servidor...' />
        )}
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title='Visão geral'
      description='Uma visão unificada da sua infraestrutura e dos seus serviços.'
      footer={{
        primary: 'Recursos do host em tempo real · demais painéis demonstrativos',
        secondary: 'Sentinel / Observabilidade',
      }}
    >
      {error && <p className={styles.error}>{error}</p>}
      <div className={styles.preview}>
        <span className={styles.previewMark}>AO VIVO</span>
        <p>
          Recursos coletados de {overview.hostname}
          <span> · Os demais painéis são demonstrativos.</span>
        </p>
      </div>
      <MetricGrid metrics={serverOverviewToDashboardMetrics(overview)} />
      <Panel
        title='Tráfego de requisições'
        description='Distribuição de tráfego nas últimas 24 horas'
        action={
          <Link to='/requests'>
            Explorar requisições
            <ArrowUpRight size={13} />
          </Link>
        }
      >
        <div className={styles.trafficTotal}>
          <strong>{dashboardMock.trafficTotal}</strong>
          <span>requisições no período</span>
        </div>
        <TimeSeriesChart
          points={dashboardMock.traffic}
          label='Requisições por segundo'
          unit='req/s'
        />
      </Panel>
      <div className={styles.summaries}>
        {dashboardMock.summaries.map((summary) => (
          <OverviewCard key={summary.path} {...summary} />
        ))}
      </div>
    </PageContainer>
  );
}
