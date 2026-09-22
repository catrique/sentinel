import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { formatPercentage } from '../../../../shared/formatters/format-percentage';
import { formatNumber } from '../../../../shared/utils/format';
import { OverviewCard } from '../../components/OverviewCard/OverviewCard';
import { useRequestsOverview } from '../../../requests/hooks/use-requests-overview';
import { useServerOverview } from '../../../server/hooks/use-server-overview';
import { serverOverviewToDashboardMetrics } from '../../adapters/server-overview-to-dashboard-metrics';
import { dashboardMock } from '../../mocks/dashboard.mock';
import styles from './DashboardPage.module.css';

export function DashboardPage() {
  const { overview, cpuHistory, error } = useServerOverview();
  const { overview: requestsOverview, error: requestsError } =
    useRequestsOverview();

  if (!overview) {
    return (
      <PageContainer
        title='Visão geral'
        description='Uma visão unificada da sua infraestrutura e dos seus serviços.'
        footer={{
          primary: 'Recursos e tráfego em tempo real · demais painéis demonstrativos',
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
        primary: 'Recursos e tráfego em tempo real · demais painéis demonstrativos',
        secondary: 'Sentinel / Observabilidade',
      }}
    >
      {error && <p className={styles.error}>{error}</p>}
      <div className={styles.preview}>
        <span className={styles.previewMark}>AO VIVO</span>
        <p>
          Recursos coletados de {overview.hostname}
          <span> · Tráfego obtido do log estruturado do Nginx.</span>
        </p>
      </div>
      <MetricGrid
        metrics={serverOverviewToDashboardMetrics(overview, cpuHistory)}
      />
      <Panel
        title='Tráfego de requisições'
        description='Visão atual da coleta estruturada do Nginx'
        action={
          <Link to='/requests'>
            Explorar requisições
            <ArrowUpRight size={13} />
          </Link>
        }
      >
        {requestsOverview?.availability.state === 'available' ? (
          <dl className={styles.requestStats}>
            <div>
              <dt>Requests hoje</dt>
              <dd>{formatNumber(requestsOverview.requests.today)}</dd>
            </div>
            <div>
              <dt>Latência P95</dt>
              <dd>{requestsOverview.latency.p95_ms} ms</dd>
            </div>
            <div>
              <dt>Taxa de erros</dt>
              <dd>{formatPercentage(requestsOverview.error_rate_percent)}</dd>
            </div>
            <div>
              <dt>IPs únicos</dt>
              <dd>{formatNumber(requestsOverview.unique_ips)}</dd>
            </div>
          </dl>
        ) : requestsOverview ? (
          <EmptyState
            title='Coleta de requisições indisponível'
            description={requestsOverview.availability.message}
          />
        ) : requestsError ? (
          <EmptyState
            title='Não foi possível consultar o tráfego'
            description={requestsError}
          />
        ) : (
          <LoadingState message='Consultando tráfego do Nginx...' />
        )}
      </Panel>
      <div className={styles.summaries}>
        {dashboardMock.summaries.map((summary) => (
          <OverviewCard key={summary.path} {...summary} />
        ))}
      </div>
    </PageContainer>
  );
}
