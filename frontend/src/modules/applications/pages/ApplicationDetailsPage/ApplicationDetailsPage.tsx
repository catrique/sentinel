import { ArrowLeft } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import { DetailList } from '../../../../shared/components/DetailList/DetailList';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { HttpStatusBadge } from '../../../../shared/components/HttpStatusBadge/HttpStatusBadge';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { formatNumber, formatPercent } from '../../../../shared/utils/format';
import { ApplicationStatus } from '../../components/ApplicationStatus/ApplicationStatus';
import { EndpointTable } from '../../components/EndpointTable/EndpointTable';
import {
  applicationDetailsMock,
  applicationsMock,
} from '../../mocks/applications.mock';
import styles from './ApplicationDetailsPage.module.css';

export function ApplicationDetailsPage() {
  const { applicationId } = useParams();
  const app = applicationsMock.find((item) => item.id === applicationId);
  if (!app)
    return (
      <PageContainer
        title='Sistema não encontrado'
        description='O identificador solicitado não faz parte desta demonstração.'
      >
        <EmptyState
          title='Nenhum sistema encontrado'
          description='Escolha um sistema na listagem para visualizar seus detalhes.'
          action={<Link to='/applications'>Voltar aos sistemas</Link>}
        />
      </PageContainer>
    );
  const detail = applicationDetailsMock[app.id];
  return (
    <PageContainer
      title={app.name}
      description={app.description}
      action={<ApplicationStatus status={app.status} />}
    >
      <Link className={styles.back} to='/applications'>
        <ArrowLeft size={14} />
        Todos os sistemas
      </Link>
      <Panel
        title='Informações do processo'
        description='Snapshot demonstrativo do serviço'
      >
        <DetailList
          items={[
            { label: 'PID', value: String(app.pid) },
            { label: 'Porta', value: String(app.port) },
            { label: 'Uptime', value: app.uptime },
            { label: 'Último restart', value: app.lastRestart },
            { label: 'Último deploy', value: app.lastDeploy },
            { label: 'Último acesso', value: app.lastAccess },
            { label: 'Requests hoje', value: formatNumber(app.requestsToday) },
          ]}
        />
      </Panel>
      <MetricGrid
        metrics={(['p50', 'p90', 'p95', 'p99'] as const).map((key) => ({
          label: key.toUpperCase(),
          value: String(app[key]),
          unit: 'ms',
          description: 'Latência · últimas 24 horas',
        }))}
      />
      <Panel title='Latência' description='Percentil 95 ao longo do período'>
        <TimeSeriesChart points={detail.latency} label='P95' unit='ms' />
      </Panel>
      <Panel
        title='Endpoints'
        description='Volume e distribuição de latência por rota'
      >
        <EndpointTable endpoints={detail.endpoints} />
      </Panel>
      <div className={styles.bottom}>
        <Panel title='Erros' description='Ocorrências demonstrativas recentes'>
          <DataTable
            rows={detail.errors}
            rowKey={(row) => row.id}
            caption='Erros do sistema'
            columns={[
              {
                key: 'code',
                label: 'Status',
                render: (row) => <HttpStatusBadge status={Number(row.code)} />,
              },
              {
                key: 'path',
                label: 'Endpoint',
                render: (row) => <code>{row.endpoint}</code>,
              },
              {
                key: 'count',
                label: 'Ocorrências',
                numeric: true,
                render: (row) => row.occurrences,
              },
              {
                key: 'last',
                label: 'Último registro',
                render: (row) => row.lastSeen,
              },
            ]}
          />
        </Panel>
        <Panel title='Recursos' description='Consumo do processo'>
          <MetricGrid
            metrics={[
              {
                label: 'CPU',
                value: formatNumber(app.cpu),
                unit: '%',
                progress: app.cpu,
                description: 'Uso do processador',
              },
              {
                label: 'RAM',
                value: String(app.ramMb),
                unit: 'MB',
                description: 'Memória residente',
              },
            ]}
          />
          <p className={styles.errorRate}>
            Taxa de erros <strong>{formatPercent(app.errorRate)}</strong>
          </p>
        </Panel>
      </div>
    </PageContainer>
  );
}
