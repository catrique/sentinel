import { useState } from 'react';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { SectionHeader } from '../../../../shared/components/SectionHeader/SectionHeader';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatNumber } from '../../../../shared/utils/format';
import { EndpointStatisticsTable } from '../../components/EndpointStatisticsTable/EndpointStatisticsTable';
import { RequestExplorer } from '../../components/RequestExplorer/RequestExplorer';
import { RequestErrorsTable } from '../../components/RequestErrorsTable/RequestErrorsTable';
import { RequestTrafficChart } from '../../components/RequestTrafficChart/RequestTrafficChart';
import { StatusDistribution } from '../../components/StatusDistribution/StatusDistribution';
import { TopRequestSources } from '../../components/TopRequestSources/TopRequestSources';
import { useFilteredRequests } from '../../hooks/use-filtered-requests';
import { useRequestsOverview } from '../../hooks/use-requests-overview';
import { useRequestsPageData } from '../../hooks/use-requests-page-data';
import {
  type EndpointSort,
  type RequestsBucket,
  type RequestsPeriod,
} from '../../models/request.model';
import styles from './RequestsPage.module.css';

function bucketForPeriod(period: RequestsPeriod): RequestsBucket {
  if (period === '15m') return 'second';
  if (period === '24h') return 'hour';
  return 'minute';
}

export function RequestsPage() {
  const [period, setPeriod] = useState<RequestsPeriod>('1h');
  const [sort, setSort] = useState<EndpointSort>('requests');
  const { overview, error: overviewError } = useRequestsOverview();
  const { timeseries, recent, endpoints, errors, error: dataError, recentError } =
    useRequestsPageData(
      period,
      bucketForPeriod(period),
      sort,
    );
  const explorer = useFilteredRequests(recent?.items);

  if (!overview) {
    return (
      <PageContainer
        title='Requisições'
        description='Explore o tráfego HTTP, a latência e os códigos de resposta.'
        footer={{
          primary: 'Eventos estruturados do Nginx',
          secondary: 'Sentinel / Tempo real',
        }}
      >
        {overviewError ? (
          <EmptyState
            title='Telemetria HTTP indisponível'
            description={overviewError}
          />
        ) : (
          <LoadingState message='Carregando eventos do Nginx...' />
        )}
      </PageContainer>
    );
  }

  if (overview.telemetry_status !== 'active') {
    return (
      <PageContainer
        title='Requisições'
        description='Explore o tráfego HTTP, a latência e os códigos de resposta.'
        footer={{
          primary: 'Eventos estruturados do Nginx',
          secondary: 'Sentinel / Tempo real',
        }}
      >
        <EmptyState
          title='Telemetria HTTP indisponível'
          description={overview.availability.message}
        />
      </PageContainer>
    );
  }

  const requestMetrics = [
    { label: 'Requests hoje', value: formatNumber(overview.requests.today), description: 'Volume desde 00:00 no horário local do servidor' },
    { label: 'Última hora', value: formatNumber(overview.requests.last_hour), description: 'Janela móvel de 60 minutos' },
    { label: 'Último minuto', value: formatNumber(overview.requests.last_minute), description: 'Janela móvel de 60 segundos' },
    { label: 'Último segundo', value: formatNumber(overview.requests.last_second), description: 'Janela móvel de um segundo' },
    { label: 'IPs únicos', value: formatNumber(overview.unique_ips), description: 'Origens distintas hoje' },
  ];
  const latencyMetrics = ([
    ['Média', overview.latency.average_ms],
    ['P50', overview.latency.p50_ms],
    ['P90', overview.latency.p90_ms],
    ['P95', overview.latency.p95_ms],
    ['P99', overview.latency.p99_ms],
    ['Máxima', overview.latency.max_ms],
  ] as const).map(([label, value]) => ({
    label: String(label),
    value:
      value === null
        ? '—'
        : new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(
            value,
          ),
    unit: value === null ? undefined : 'ms',
    description: 'Request time do Nginx',
  }));

  return (
    <PageContainer
      title='Requisições'
      description='Explore o tráfego HTTP, a latência e os códigos de resposta.'
      action={<StatusBadge tone='success'>Coleta ativa</StatusBadge>}
      footer={{
        primary: 'Eventos estruturados do Nginx · atualização automática',
        secondary: 'Sentinel / Tempo real',
      }}
    >
      {(overviewError || dataError) && (
        <p className={styles.error}>{overviewError ?? dataError}</p>
      )}
      <div className={styles.coverage}>
        <span>
          Cobertura:{' '}
          {overview.coverage_start
            ? `${formatDateTime(overview.coverage_start)} até ${formatDateTime(overview.coverage_end ?? overview.coverage_start)}`
            : 'sem eventos'}
        </span>
        <span>{formatNumber(overview.events_loaded)} eventos em memória</span>
        {overview.truncated && <strong>Cobertura parcial</strong>}
      </div>
      <MetricGrid metrics={requestMetrics} />
      <section className={styles.latency}>
        <SectionHeader
          title='Latência'
          description='Distribuição de request_time convertida para milissegundos'
        />
        <MetricGrid metrics={latencyMetrics} />
      </section>
      <div className={styles.controlBar}>
        <label>
          Período
          <select
            value={period}
            onChange={(event) => setPeriod(event.target.value as RequestsPeriod)}
          >
            <option value='15m'>15 minutos</option>
            <option value='1h'>1 hora</option>
            <option value='6h'>6 horas</option>
            <option value='24h'>24 horas</option>
          </select>
        </label>
        <label>
          Ordenar endpoints
          <select
            value={sort}
            onChange={(event) => setSort(event.target.value as EndpointSort)}
          >
            <option value='requests'>Requests</option>
            <option value='p95'>P95</option>
            <option value='errors'>Erros</option>
          </select>
        </label>
      </div>
      <div className={styles.analytics}>
        <Panel
          title='Tráfego ao longo do tempo'
          description={`Requests e erros nas últimas ${period}`}
        >
          {timeseries ? (
            <RequestTrafficChart points={timeseries.buckets} />
          ) : (
            <LoadingState message='Carregando série temporal...' />
          )}
        </Panel>
        <StatusDistribution overview={overview} />
      </div>
      <TopRequestSources
        ips={overview.top_ips}
        applications={overview.top_applications}
      />
      <RequestExplorer recent={recent} error={recentError} explorer={explorer} />
      <section className={styles.results}>
        <SectionHeader
          title='Endpoints'
          description='Estatísticas agrupadas por sistema, método e endpoint normalizado'
          action={<span>{endpoints?.items.length ?? 0} endpoints</span>}
        />
        {endpoints ? (
          <EndpointStatisticsTable items={endpoints.items} />
        ) : (
          <LoadingState message='Calculando endpoints...' />
        )}
      </section>
      <section className={styles.results}>
        <SectionHeader
          title='Top erros'
          description='Ocorrências 4xx e 5xx agrupadas por origem'
          action={<span>{errors?.items.length ?? 0} grupos</span>}
        />
        {errors ? (
          <RequestErrorsTable items={errors.items} />
        ) : (
          <LoadingState message='Calculando erros...' />
        )}
      </section>
    </PageContainer>
  );
}
