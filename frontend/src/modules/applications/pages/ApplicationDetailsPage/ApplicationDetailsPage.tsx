import { ArrowLeft } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { DetailList } from '../../../../shared/components/DetailList/DetailList';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { formatMs, formatNumber, formatPercent } from '../../../../shared/utils/format';
import { ApplicationErrorsTable } from '../../components/ApplicationErrorsTable/ApplicationErrorsTable';
import { ApplicationRecentAccessTable } from '../../components/ApplicationRecentAccessTable/ApplicationRecentAccessTable';
import { ApplicationStatus } from '../../components/ApplicationStatus/ApplicationStatus';
import { EndpointTable } from '../../components/EndpointTable/EndpointTable';
import { ProcessTable } from '../../components/ProcessTable/ProcessTable';
import {
  formatBytes,
  formatDuration,
  formatOptionalDate,
} from '../../helpers/application-format';
import { useApplication } from '../../hooks/use-application';
import styles from './ApplicationDetailsPage.module.css';

export function ApplicationDetailsPage() {
  const { applicationId } = useParams();
  const { application: app, error } = useApplication(applicationId);

  if (!app) {
    return (
      <PageContainer
        title={error ? 'Sistema não encontrado' : 'Carregando sistema'}
        description='Monitoramento da aplicação configurada neste servidor.'
      >
        {error ? (
          <EmptyState
            title='Nenhum sistema encontrado'
            description={error}
            action={<Link to='/applications'>Voltar aos sistemas</Link>}
          />
        ) : (
          <LoadingState message='Consultando aplicação...' />
        )}
      </PageContainer>
    );
  }

  const hasHttpTelemetry = app.request_telemetry_status === 'active';
  const telemetryStatusLabel = hasHttpTelemetry ? 'Ativa' : 'Indisponível';
  const telemetryDescription = hasHttpTelemetry
    ? 'Dados do log estruturado do Nginx'
    : 'Telemetria HTTP indisponível';
  const coverageDescription = !hasHttpTelemetry
    ? telemetryDescription
    : app.http.coverage.coverage_from && app.http.coverage.coverage_to
      ? `${app.http.coverage.partial ? 'Cobertura parcial' : 'Cobertura disponível'} de ${formatOptionalDate(app.http.coverage.coverage_from)} até ${formatOptionalDate(app.http.coverage.coverage_to)} · ${formatNumber(app.http.coverage.events_loaded)} eventos carregados.`
      : 'Coleta ativa; ainda não há eventos HTTP na janela disponível.';

  return (
    <PageContainer
      title={app.name}
      description='Runtime e tráfego correlacionados em tempo real.'
      action={<ApplicationStatus status={app.status} />}
    >
      <Link className={styles.back} to='/applications'>
        <ArrowLeft size={14} />
        Todos os sistemas
      </Link>
      {error && <p className={styles.error}>{error}</p>}
      <MetricGrid
        metrics={[
          { label: 'CPU', value: formatNumber(app.cpu_percent), unit: app.cpu_percent === null ? undefined : '%', description: 'Soma dos processos disponíveis' },
          { label: 'RAM', value: formatBytes(app.memory_bytes), description: 'Memória residente total' },
          { label: 'Uptime', value: formatDuration(app.uptime_seconds), description: 'Menor uptime entre processos online' },
          { label: 'Restarts', value: formatNumber(app.restart_count), description: 'Total dos processos configurados' },
        ]}
      />
      {app.daily_requests?.some((item) => item.popularity_requests > 0) && <Panel title='Utilização · últimos 7 dias' description='Requisições públicas observadas por dia.'>
        <TimeSeriesChart points={app.daily_requests.filter((item) => item.popularity_requests !== null).map((item) => ({ label: item.day, value: item.popularity_requests }))} label='Requisições' unit='requests' />
      </Panel>}
      {app.availability_events?.length ? <Panel title='Histórico de disponibilidade' description='Transições de estado observadas pelo Sentinel.'>
        <ol className={styles.events}>{app.availability_events.slice(-12).reverse().map((event, index) => <li key={`${event.observed_at}-${index}`}><strong>{event.status}</strong><time dateTime={event.observed_at}>{formatOptionalDate(event.observed_at)}</time></li>)}</ol>
      </Panel> : null}
      <Panel title='Informações' description='Runtime e publicação da aplicação'>
        <DetailList
          items={[
            { label: 'Process manager', value: app.process_manager?.toUpperCase() ?? 'Não configurado' },
            { label: 'Processos', value: app.processes.map((process) => process.name).join(', ') || '—' },
            { label: 'PIDs', value: app.processes.map((process) => process.pid).filter(Boolean).join(', ') || '—' },
            { label: 'Restarts', value: formatNumber(app.restart_count) },
            {
              label: app.restart_count > 0 ? 'Último reinício / início atual' : 'Último início',
              value: formatOptionalDate(app.last_start_at),
            },
            { label: 'Última publicação', value: formatOptionalDate(app.last_publication_at) },
          ]}
        />
      </Panel>
      <Panel title='Telemetria HTTP' description='Atividade atribuída a esta aplicação pelo prefixo configurado'>
        <MetricGrid
          metrics={[
            { label: 'Requests hoje', value: formatNumber(app.http.requests_today), description: hasHttpTelemetry ? 'Desde 00:00 no horário local do servidor' : telemetryDescription },
            { label: 'Última hora', value: formatNumber(app.http.requests_last_hour), description: hasHttpTelemetry ? 'Janela móvel de 60 minutos' : telemetryDescription },
            { label: 'IPs únicos', value: formatNumber(app.http.unique_ips_today), description: hasHttpTelemetry ? 'Endereços válidos observados hoje' : telemetryDescription },
            { label: 'P95', value: formatNumber(app.http.latency.p95_ms), unit: app.http.latency.p95_ms === null ? undefined : 'ms', description: hasHttpTelemetry ? 'Latência HTTP de hoje' : telemetryDescription },
            { label: 'Erro', value: formatNumber(app.http.errors.error_rate_percent), unit: app.http.errors.error_rate_percent === null ? undefined : '%', description: hasHttpTelemetry ? `${formatNumber(app.http.errors['4xx'])} respostas 4xx · ${formatNumber(app.http.errors['5xx'])} respostas 5xx` : telemetryDescription },
          ]}
        />
        <DetailList
          items={[
            { label: 'Status', value: telemetryStatusLabel },
            { label: 'Último acesso', value: formatOptionalDate(app.http.last_access.timestamp) },
            { label: 'Último IP', value: app.http.last_access.client_ip ?? '—' },
          ]}
        />
        <p className={styles.coverage} title='Dados referentes à janela atualmente disponível no Sentinel.'>
          {coverageDescription}
        </p>
      </Panel>
      <Panel title='Acessos recentes' description='Até 20 eventos mais recentes desta aplicação'>
        {app.recent_accesses.length ? (
          <ApplicationRecentAccessTable accesses={app.recent_accesses} />
        ) : (
          <EmptyState
            title={hasHttpTelemetry ? 'Nenhum acesso na janela disponível' : 'Sem telemetria HTTP'}
            description={hasHttpTelemetry ? 'A coleta está ativa, mas ainda não há eventos correlacionados a esta aplicação.' : telemetryDescription}
          />
        )}
      </Panel>
      <Panel title='Processos' description='Snapshot seguro dos processos configurados'>
        {app.processes.length ? (
          <ProcessTable processes={app.processes} />
        ) : (
          <EmptyState title='Runtime indisponível' description='Nenhum processo associado foi identificado nesta amostra.' />
        )}
      </Panel>
      <Panel title='Latência' description='Requests de hoje, calculados pelo módulo HTTP'>
        <MetricGrid
          metrics={([
            ['Média', app.latency.average_ms],
            ['P90', app.latency.p90_ms],
            ['P95', app.latency.p95_ms],
            ['P99', app.latency.p99_ms],
          ] as const).map(([label, value]) => ({
            label,
            value: formatNumber(value),
            unit: value === null ? undefined : 'ms',
            description: hasHttpTelemetry ? 'Latência observada' : telemetryDescription,
          }))}
        />
      </Panel>
      <Panel title='Endpoints' description='Volume e latência nas últimas 24 horas'>
        {app.endpoints.length ? (
          <EndpointTable endpoints={app.endpoints} />
        ) : (
          <EmptyState
            title={hasHttpTelemetry ? 'Sem endpoints no período' : 'Sem telemetria HTTP'}
            description={hasHttpTelemetry ? 'Ainda não há requests correlacionadas a este sistema.' : telemetryDescription}
          />
        )}
      </Panel>
      <Panel title='Endpoints mais lentos' description='Ordenados pela latência P95 nas últimas 24 horas'>
        {app.slowest_endpoints.length ? (
          <EndpointTable
            endpoints={app.slowest_endpoints}
            caption='Endpoints mais lentos nas últimas 24 horas'
          />
        ) : (
          <EmptyState
            title={hasHttpTelemetry ? 'Sem endpoints no período' : 'Sem telemetria HTTP'}
            description={hasHttpTelemetry ? 'Ainda não há requests correlacionadas a este sistema.' : telemetryDescription}
          />
        )}
      </Panel>
      <Panel title='Top erros' description='Ocorrências nas últimas 24 horas'>
        {app.top_errors.length ? (
          <ApplicationErrorsTable errors={app.top_errors} />
        ) : (
          <EmptyState
            title={hasHttpTelemetry ? 'Nenhum erro no período' : 'Sem telemetria HTTP'}
            description={hasHttpTelemetry ? 'Não foram observadas respostas 4xx ou 5xx.' : telemetryDescription}
          />
        )}
      </Panel>
      <p className={styles.errorRate}>
        Taxa de erros <strong>{formatPercent(app.errors.error_rate_percent)}</strong>
        <span>Latência média {formatMs(app.latency.average_ms)}</span>
      </p>
    </PageContainer>
  );
}
