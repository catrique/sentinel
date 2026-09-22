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
import { useApplications } from '../../../applications/hooks/use-applications';
import type { OverviewSummary } from '../../models/dashboard.model';
import { useDatabaseOverview } from '../../../database/hooks/use-database-overview';
import { formatRate } from '../../../database/helpers/database-format';
import styles from './DashboardPage.module.css';

export function DashboardPage() {
  const { overview, cpuHistory, error } = useServerOverview();
  const { overview: requestsOverview, error: requestsError } =
    useRequestsOverview();
  const { applications, error: applicationsError } = useApplications();
  const { overview: databaseOverview, error: databaseError } =
    useDatabaseOverview();

  const applicationSummary: OverviewSummary = {
    title: 'Aplicações',
    path: '/applications',
    value: applications ? String(applications.length) : '—',
    unit: 'sistemas',
    description: applicationsError ?? 'Disponibilidade da operação',
    rows: [
      {
        label: 'Online',
        value: applications
          ? String(applications.filter((app) => app.status === 'online').length)
          : '—',
        tone: 'success',
      },
      {
        label: 'Degradado',
        value: applications
          ? String(applications.filter((app) => app.status === 'degraded').length)
          : '—',
        tone: 'warning',
      },
      {
        label: 'Offline',
        value: applications
          ? String(applications.filter((app) => app.status === 'offline').length)
          : '—',
        tone: 'danger',
      },
    ],
  };
  const databaseStatus = databaseOverview?.status;
  const databaseStatusLabel = {
    online: 'Online',
    offline: 'Offline',
    unavailable: 'Indisponível',
    disabled: 'Não configurado',
  }[databaseStatus ?? 'disabled'];
  const databaseSummary: OverviewSummary = {
    title: 'MySQL',
    path: '/database',
    value: databaseOverview ? formatRate(databaseOverview.queries.per_second) : '—',
    unit: 'queries/s',
    description: databaseError ?? databaseOverview?.message ?? 'Consultando monitoramento',
    rows: [
      {
        label: 'Conexões',
        value:
          databaseOverview?.connections.current === null ||
          databaseOverview?.connections.current === undefined
            ? '—'
            : `${databaseOverview.connections.current} / ${databaseOverview.connections.max ?? '—'}`,
        tone: 'neutral',
      },
      {
        label: 'CPU',
        value: databaseOverview?.process
          ? `${formatRate(databaseOverview.process.cpu_percent)}%`
          : '—',
        tone: 'neutral',
      },
      {
        label: 'Status',
        value: databaseStatusLabel,
        tone:
          databaseStatus === 'online'
            ? 'success'
            : databaseStatus === 'offline'
              ? 'danger'
              : 'neutral',
      },
    ],
  };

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
        {requestsOverview?.telemetry_status === 'active' ? (
          <dl className={styles.requestStats}>
            <div>
              <dt>Requests hoje</dt>
              <dd>{formatNumber(requestsOverview.requests.today)}</dd>
            </div>
            <div>
              <dt>Latência P95</dt>
              <dd>
                {requestsOverview.latency.p95_ms === null
                  ? '—'
                  : `${formatNumber(requestsOverview.latency.p95_ms)} ms`}
              </dd>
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
        <OverviewCard {...applicationSummary} />
        <OverviewCard {...databaseSummary} />
        {dashboardMock.summaries.map((summary) => (
          <OverviewCard key={summary.path} {...summary} />
        ))}
      </div>
    </PageContainer>
  );
}
