import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { OverviewCard } from '../../components/OverviewCard/OverviewCard';
import { dashboardMock } from '../../mocks/dashboard.mock';
import styles from './DashboardPage.module.css';

export function DashboardPage() {
  return (
    <PageContainer
      title='Visão geral'
      description='Uma visão unificada da sua infraestrutura e dos seus serviços.'
    >
      <div className={styles.preview}>
        <span className={styles.previewMark}>PRÉVIA</span>
        <p>
          Métricas demonstrativas
          <span> · O status da API é validado na sua sessão.</span>
        </p>
      </div>
      <MetricGrid metrics={dashboardMock.resources} />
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
