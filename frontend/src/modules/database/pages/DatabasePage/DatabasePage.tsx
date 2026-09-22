import { Database } from 'lucide-react';
import { DetailList } from '../../../../shared/components/DetailList/DetailList';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { formatNumber } from '../../../../shared/utils/format';
import { BufferPoolPanel } from '../../components/BufferPoolPanel/BufferPoolPanel';
import { DatabaseProcessTable } from '../../components/DatabaseProcessTable/DatabaseProcessTable';
import { DatabaseSchemaTable } from '../../components/DatabaseSchemaTable/DatabaseSchemaTable';
import { DatabaseTableTable } from '../../components/DatabaseTableTable/DatabaseTableTable';
import { formatBytes, formatRate, formatUptime } from '../../helpers/database-format';
import { useDatabasePageData } from '../../hooks/use-database-page-data';
import type { DatabaseStatus } from '../../queries/get-database-overview/get-database-overview.model';
import styles from './DatabasePage.module.css';

const statusPresentation: Record<DatabaseStatus, { label: string; tone: 'success' | 'danger' | 'warning' | 'neutral' }> = {
  online: { label: 'Online', tone: 'success' },
  offline: { label: 'Offline', tone: 'danger' },
  unavailable: { label: 'Indisponível', tone: 'warning' },
  disabled: { label: 'Desativado', tone: 'neutral' },
};

const chartTime = new Intl.DateTimeFormat('pt-BR', {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
});

export function DatabasePage() {
  const { overview, timeseries, schemas, tables, processes, error } =
    useDatabasePageData();

  if (!overview) {
    return (
      <PageContainer title='Banco de dados' description='Capacidade, desempenho e atividade da camada de dados.'>
        {error ? <EmptyState title='Monitoramento indisponível' description={error} /> : <LoadingState message='Consultando monitoramento MySQL...' />}
      </PageContainer>
    );
  }

  const status = statusPresentation[overview.status];
  const instanceDescription = overview.status === 'online'
    ? `Versão ${overview.server.version ?? '—'} · Uptime ${formatUptime(overview.server.uptime_seconds)}`
    : overview.status === 'offline'
      ? 'Não foi possível conectar ao servidor.'
      : overview.status === 'unavailable'
        ? 'Não foi possível coletar as métricas.'
        : overview.message;
  const queryPoints = (timeseries?.items ?? []).flatMap((point) => point.queries_per_second === null ? [] : [{
    label: chartTime.format(new Date(point.timestamp)),
    value: point.queries_per_second,
  }]);
  const connectionPoints = (timeseries?.items ?? []).flatMap((point) => point.connections === null ? [] : [{
    label: chartTime.format(new Date(point.timestamp)),
    value: point.connections,
  }]);

  return (
    <PageContainer title='Banco de dados' description='Capacidade, desempenho e atividade da camada de dados.'>
      {error && <p className={styles.error}>{error}</p>}
      <div className={styles.instance}>
        <span className={styles.icon}><Database size={21} aria-hidden='true' /></span>
        <div>
          <h2>MySQL</h2>
          <p>{instanceDescription}</p>
        </div>
        <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
      </div>

      {overview.status === 'disabled' ? (
        <EmptyState title='Monitoramento do MySQL não configurado' description='Ative SENTINEL_MYSQL_ENABLED e configure o usuário de monitoramento no backend.' />
      ) : (
        <>
          <MetricGrid metrics={[
            { label: 'Queries/s', value: formatRate(overview.queries.per_second), description: 'Taxa desde a amostra anterior' },
            { label: 'Conexões', value: overview.connections.current === null ? '—' : formatNumber(overview.connections.current), unit: overview.connections.max === null ? undefined : `/ ${formatNumber(overview.connections.max)}`, description: overview.connections.usage_percent === null ? 'Capacidade indisponível' : `${overview.connections.usage_percent}% da capacidade`, progress: overview.connections.usage_percent ?? undefined },
            { label: 'CPU', value: formatRate(overview.process?.cpu_percent ?? null), unit: overview.process?.cpu_percent != null ? '%' : undefined, description: overview.process ? `${overview.process.name} · PID ${overview.process.pid}` : 'Processo não identificado' },
            { label: 'RAM', value: overview.process ? formatBytes(overview.process.memory_bytes) : '—', description: 'Memória residente do processo' },
            { label: 'Slow Queries', value: overview.queries.slow_queries_total === null ? '—' : formatNumber(overview.queries.slow_queries_total), description: 'Contador global acumulado', tone: overview.queries.slow_queries_total === null ? undefined : overview.queries.slow_queries_total > 0 ? 'warning' : 'success' },
          ]} />

          <div className={styles.charts}>
            <Panel title='Queries por segundo' description='Janela recente em memória'>
              {queryPoints.length ? <TimeSeriesChart points={queryPoints} label='Queries por segundo' unit='queries/s' /> : <EmptyState title='Taxa indisponível' description='São necessárias duas amostras válidas do contador.' />}
            </Panel>
            <Panel title='Conexões' description='Conexões abertas na janela recente'>
              {connectionPoints.length ? <TimeSeriesChart points={connectionPoints} label='Conexões' unit='conexões' /> : <EmptyState title='Conexões indisponíveis' description='Aguardando amostras válidas do contador de conexões.' />}
            </Panel>
          </div>

          <Panel title='Atividade' description='Taxas calculadas entre snapshots do status global'>
            <DetailList items={[
              { label: 'SELECTs/s', value: formatRate(overview.queries.selects_per_second) },
              { label: 'INSERTs/s', value: formatRate(overview.queries.inserts_per_second) },
              { label: 'UPDATEs/s', value: formatRate(overview.queries.updates_per_second) },
              { label: 'DELETEs/s', value: formatRate(overview.queries.deletes_per_second) },
              { label: 'Conexões em execução', value: overview.connections.running === null ? '—' : formatNumber(overview.connections.running) },
              { label: 'Conexões abortadas', value: overview.connections.aborted === null ? '—' : formatNumber(overview.connections.aborted) },
              { label: 'Recebido/s', value: formatBytes(overview.network.received_bytes_per_second) },
              { label: 'Enviado/s', value: formatBytes(overview.network.sent_bytes_per_second) },
            ]} />
          </Panel>

          <Panel title='InnoDB Buffer Pool' description='Uso informado pelos contadores oficiais do InnoDB'>
            <BufferPoolPanel bufferPool={overview.buffer_pool} />
          </Panel>

          <Panel title='Bancos' description={schemas?.message ?? 'Aguardando catálogo'}>
            {schemas?.status === 'available' && schemas.items.length ? <DatabaseSchemaTable schemas={schemas.items} /> : <EmptyState title='Bancos indisponíveis' description={schemas?.message ?? 'Aguardando primeira coleta do catálogo.'} />}
          </Panel>

          <Panel title='Maiores tabelas' description={tables?.message ?? 'Aguardando catálogo'}>
            {tables?.status === 'available' && tables.items.length ? <DatabaseTableTable tables={tables.items} /> : <EmptyState title='Tabelas indisponíveis' description={tables?.message ?? 'Aguardando primeira coleta do catálogo.'} />}
          </Panel>

          <Panel title='Queries em execução' description={processes?.message ?? 'Aguardando process list'}>
            {processes?.status === 'available' && processes.items.length ? <DatabaseProcessTable processes={processes.items} /> : <EmptyState title={processes?.status === 'available' ? 'Nenhuma query em execução' : 'Process list indisponível'} description={processes?.message ?? 'Aguardando primeira coleta.'} />}
          </Panel>
        </>
      )}
    </PageContainer>
  );
}
