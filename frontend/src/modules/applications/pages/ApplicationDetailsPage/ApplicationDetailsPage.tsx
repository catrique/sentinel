import { ArrowLeft } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { DetailList } from '../../../../shared/components/DetailList/DetailList';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { formatMs, formatNumber, formatPercent } from '../../../../shared/utils/format';
import { ApplicationErrorsTable } from '../../components/ApplicationErrorsTable/ApplicationErrorsTable';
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
          { label: 'CPU', value: formatNumber(app.cpu_percent), unit: '%', description: 'Soma dos processos configurados' },
          { label: 'RAM', value: formatBytes(app.memory_bytes), description: 'Memória residente total' },
          { label: 'Requests hoje', value: formatNumber(app.requests_today), description: `${formatNumber(app.requests_last_hour)} na última hora` },
          { label: 'P95', value: formatNumber(app.p95_ms), unit: 'ms', description: 'Latência HTTP hoje' },
          { label: 'Erro', value: formatNumber(app.error_rate_percent), unit: '%', description: `${app['4xx']} respostas 4xx · ${app['5xx']} respostas 5xx` },
          { label: 'Uptime', value: formatDuration(app.uptime_seconds), description: 'Menor uptime entre processos online' },
        ]}
      />
      <Panel title='Informações' description='Runtime, publicação e atividade HTTP'>
        <DetailList
          items={[
            { label: 'Process manager', value: app.process_manager?.toUpperCase() ?? 'Não configurado' },
            { label: 'Processos', value: app.processes.map((process) => process.name).join(', ') || '—' },
            { label: 'PIDs', value: app.processes.map((process) => process.pid).filter(Boolean).join(', ') || '—' },
            { label: 'Restarts', value: formatNumber(app.restart_count) },
            { label: 'Último restart', value: formatOptionalDate(app.last_restart_at) },
            { label: 'Última publicação', value: formatOptionalDate(app.last_publication_at) },
            { label: 'Último acesso', value: formatOptionalDate(app.last_access_at) },
          ]}
        />
      </Panel>
      <Panel title='Processos' description='Snapshot seguro dos processos configurados'>
        {app.processes.length ? (
          <ProcessTable processes={app.processes} />
        ) : (
          <EmptyState title='Runtime não monitorado' description='Esta aplicação não possui processos configurados no apps.yml.' />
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
            unit: 'ms',
            description: 'Latência observada',
          }))}
        />
      </Panel>
      <Panel title='Endpoints' description='Volume e latência nas últimas 24 horas'>
        {app.endpoints.length ? (
          <EndpointTable endpoints={app.endpoints} />
        ) : (
          <EmptyState title='Sem endpoints no período' description='Ainda não há requests correlacionadas a este sistema.' />
        )}
      </Panel>
      <Panel title='Endpoints mais lentos' description='Ordenados pela latência P95 nas últimas 24 horas'>
        {app.slowest_endpoints.length ? (
          <EndpointTable
            endpoints={app.slowest_endpoints}
            caption='Endpoints mais lentos nas últimas 24 horas'
          />
        ) : (
          <EmptyState title='Sem endpoints no período' description='Ainda não há requests correlacionadas a este sistema.' />
        )}
      </Panel>
      <Panel title='Top erros' description='Ocorrências nas últimas 24 horas'>
        {app.top_errors.length ? (
          <ApplicationErrorsTable errors={app.top_errors} />
        ) : (
          <EmptyState title='Nenhum erro no período' description='Não foram observadas respostas 4xx ou 5xx.' />
        )}
      </Panel>
      <p className={styles.errorRate}>
        Taxa de erros <strong>{formatPercent(app.errors.error_rate_percent)}</strong>
        <span>Latência média {formatMs(app.latency.average_ms)}</span>
      </p>
    </PageContainer>
  );
}
