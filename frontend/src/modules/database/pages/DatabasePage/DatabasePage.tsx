import { Database } from 'lucide-react';
import { useMemo, useState } from 'react';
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
import { DatabaseConnectionsExplorer } from '../../components/DatabaseConnectionsExplorer/DatabaseConnectionsExplorer';
import explorerStyles from '../../components/DatabaseExplorer/DatabaseExplorer.module.css';
import { DatabasePagination } from '../../components/DatabasePagination/DatabasePagination';
import { DatabaseQueryExplorer } from '../../components/DatabaseQueryExplorer/DatabaseQueryExplorer';
import { DatabaseQueryDetails } from '../../components/DatabaseQueryDetails/DatabaseQueryDetails';
import { DatabaseSchemaTable } from '../../components/DatabaseSchemaTable/DatabaseSchemaTable';
import { DatabaseTableActivity } from '../../components/DatabaseTableActivity/DatabaseTableActivity';
import { DatabaseTableDetails } from '../../components/DatabaseTableDetails/DatabaseTableDetails';
import { DatabaseTablesExplorer } from '../../components/DatabaseTablesExplorer/DatabaseTablesExplorer';
import { formatBytes, formatRate, formatUptime } from '../../helpers/database-format';
import { useDatabasePageData, useDatabaseResource } from '../../hooks/use-database-page-data';
import type { DatabaseProcessParameters } from '../../queries/get-database-processes/get-database-processes.query';
import type { DatabaseQueryDigestParameters } from '../../queries/get-database-query-digests/get-database-query-digests.model';
import type { DatabaseSchemaParameters } from '../../queries/get-database-schemas/get-database-schemas.query';
import type { DatabaseSchemaItem } from '../../queries/get-database-schemas/get-database-schemas.model';
import type { DatabaseTableParameters } from '../../queries/get-database-tables/get-database-tables.query';
import type { DatabaseTableActivityParameters } from '../../queries/get-database-table-activity/get-database-table-activity.model';
import type { DatabaseStatus } from '../../queries/get-database-overview/get-database-overview.model';
import { databaseMonitoringService } from '../../services/database-monitoring.service';
import styles from './DatabasePage.module.css';

const statusPresentation: Record<DatabaseStatus, { label: string; tone: 'success' | 'danger' | 'warning' | 'neutral' }> = {
  online: { label: 'Online', tone: 'success' },
  offline: { label: 'Offline', tone: 'danger' },
  unavailable: { label: 'Indisponível', tone: 'warning' },
  disabled: { label: 'Desativado', tone: 'neutral' },
};
const chartTime = new Intl.DateTimeFormat('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

export function DatabasePage() {
  const [schemaParameters, setSchemaParameters] = useState<DatabaseSchemaParameters>({ sort: 'total_bytes', direction: 'desc', page: 1, pageSize: 25 });
  const [tableParameters, setTableParameters] = useState<DatabaseTableParameters>({ sort: 'total_bytes', direction: 'desc', page: 1, pageSize: 25 });
  const [connectionParameters, setConnectionParameters] = useState<DatabaseProcessParameters>({ sort: 'running_seconds', direction: 'desc', page: 1, pageSize: 25 });
  const [currentQueryParameters, setCurrentQueryParameters] = useState<DatabaseProcessParameters>({ onlyRunning: true, sort: 'running_seconds', direction: 'desc', page: 1, pageSize: 25 });
  const [digestParameters, setDigestParameters] = useState<DatabaseQueryDigestParameters>({ sort: 'total_ms', direction: 'desc', page: 1, pageSize: 25 });
  const [activityParameters, setActivityParameters] = useState<DatabaseTableActivityParameters>({ sort: 'operations', direction: 'desc', page: 1, pageSize: 25 });
  const [selectedSchema, setSelectedSchema] = useState<DatabaseSchemaItem | null>(null);
  const [selectedTable, setSelectedTable] = useState<{ schema: string; table: string } | null>(null);
  const [selectedDigest, setSelectedDigest] = useState<string | null>(null);

  const { overview: overviewResource, timeseries: timeseriesResource } = useDatabasePageData();
  const schemaStream = useMemo(() => databaseMonitoringService.watchSchemas(schemaParameters), [schemaParameters]);
  const tableStream = useMemo(() => databaseMonitoringService.watchTables(tableParameters), [tableParameters]);
  const connectionStream = useMemo(() => databaseMonitoringService.watchProcesses(connectionParameters), [connectionParameters]);
  const currentQueryStream = useMemo(() => databaseMonitoringService.watchProcesses(currentQueryParameters), [currentQueryParameters]);
  const digestStream = useMemo(() => databaseMonitoringService.watchQueryDigests(digestParameters), [digestParameters]);
  const activityStream = useMemo(() => databaseMonitoringService.watchTableActivity(activityParameters), [activityParameters]);
  const schemas = useDatabaseResource(schemaStream);
  const tables = useDatabaseResource(tableStream);
  const connections = useDatabaseResource(connectionStream);
  const currentQueries = useDatabaseResource(currentQueryStream);
  const digests = useDatabaseResource(digestStream);
  const tableActivity = useDatabaseResource(activityStream);
  const overview = overviewResource.data;
  const timeseries = timeseriesResource.data;

  if (!overview) return <PageContainer title='Banco de dados' description='Capacidade, desempenho e atividade da camada de dados.'>
    {overviewResource.error ? <EmptyState title='Monitoramento indisponível' description={overviewResource.error} /> : <LoadingState message='Consultando monitoramento MySQL...' />}
  </PageContainer>;

  const status = statusPresentation[overview.status];
  const instanceDescription = overview.status === 'online'
    ? `Versão ${overview.server.version ?? '—'} · Uptime ${formatUptime(overview.server.uptime_seconds)}`
    : overview.message;
  const queryPoints = (timeseries?.items ?? []).flatMap((point) => point.queries_per_second === null ? [] : [{ label: chartTime.format(new Date(point.timestamp)), value: point.queries_per_second }]);
  const connectionPoints = (timeseries?.items ?? []).flatMap((point) => point.connections === null ? [] : [{ label: chartTime.format(new Date(point.timestamp)), value: point.connections }]);
  const schemaNames = schemas.data?.items.map((item) => item.schema) ?? [];
  const liveResourceError = overviewResource.error ?? timeseriesResource.error;
  const schemaSort = schemaParameters.sort ?? 'total_bytes';
  const schemaDirection = schemaParameters.direction ?? 'desc';

  return <PageContainer title='Banco de dados' description='Capacidade, desempenho e atividade da camada de dados.'>
    {liveResourceError && <p className={styles.error}>{liveResourceError}</p>}
    <div className={styles.instance}>
      <span className={styles.icon}><Database size={21} aria-hidden='true' /></span>
      <div><h2>MySQL</h2><p>{instanceDescription}</p></div>
      {overviewResource.updating && <span className={styles.updating}>Atualizando…</span>}
      <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
    </div>

    {overview.status === 'disabled' ? <EmptyState title='Monitoramento do MySQL não configurado' description='Ative SENTINEL_MYSQL_ENABLED e configure o usuário de monitoramento no backend.' /> : <>
      <MetricGrid metrics={[
        { label: 'Queries/s', value: formatRate(overview.queries.per_second), description: 'Taxa desde a amostra anterior' },
        { label: 'Conexões', value: overview.connections.current === null ? '—' : formatNumber(overview.connections.current), unit: overview.connections.max === null ? undefined : `/ ${formatNumber(overview.connections.max)}`, description: overview.connections.usage_percent === null ? 'Capacidade indisponível' : `${overview.connections.usage_percent}% da capacidade`, progress: overview.connections.usage_percent ?? undefined },
        { label: 'CPU', value: formatRate(overview.process?.cpu_percent ?? null), unit: overview.process?.cpu_percent != null ? '%' : undefined, description: overview.process ? `${overview.process.name} · PID ${overview.process.pid}` : 'Processo não identificado' },
        { label: 'RAM', value: overview.process ? formatBytes(overview.process.memory_bytes) : '—', description: 'Memória residente do processo' },
        { label: 'Slow Queries', value: overview.queries.slow_queries_total === null ? '—' : formatNumber(overview.queries.slow_queries_total), description: 'Contador global acumulado', tone: overview.queries.slow_queries_total === null ? undefined : overview.queries.slow_queries_total > 0 ? 'warning' : 'success' },
      ]} />

      <div className={styles.charts}>
        <Panel title='Queries por segundo' description='Janela recente em memória'>{queryPoints.length ? <TimeSeriesChart points={queryPoints} label='Queries por segundo' unit='queries/s' /> : <p className={explorerStyles.compactEmpty}>São necessárias duas amostras válidas.</p>}</Panel>
        <Panel title='Conexões' description='Conexões abertas na janela recente'>{connectionPoints.length ? <TimeSeriesChart points={connectionPoints} label='Conexões' unit='conexões' /> : <p className={explorerStyles.compactEmpty}>Aguardando amostras válidas.</p>}</Panel>
      </div>

      <Panel title='Atividade' description='Taxas calculadas entre snapshots do status global'><DetailList items={[
        { label: 'SELECTs/s', value: formatRate(overview.queries.selects_per_second) }, { label: 'INSERTs/s', value: formatRate(overview.queries.inserts_per_second) },
        { label: 'UPDATEs/s', value: formatRate(overview.queries.updates_per_second) }, { label: 'DELETEs/s', value: formatRate(overview.queries.deletes_per_second) },
        { label: 'Conexões em execução', value: overview.connections.running === null ? '—' : formatNumber(overview.connections.running) }, { label: 'Conexões abortadas', value: overview.connections.aborted === null ? '—' : formatNumber(overview.connections.aborted) },
        { label: 'Recebido/s', value: formatBytes(overview.network.received_bytes_per_second) }, { label: 'Enviado/s', value: formatBytes(overview.network.sent_bytes_per_second) },
      ]} /></Panel>
      <Panel title='InnoDB Buffer Pool' description='Uso informado pelos contadores oficiais do InnoDB'><BufferPoolPanel bufferPool={overview.buffer_pool} /></Panel>

      <Panel title='Bancos' description={schemas.data?.message ?? 'Aguardando catálogo'}>
        <div className={explorerStyles.filters}><label className={explorerStyles.field}>Busca por banco<input value={schemaParameters.search ?? ''} onChange={(event) => setSchemaParameters({ ...schemaParameters, search: event.target.value, page: 1 })} /></label>{schemas.updating && <span className={explorerStyles.updating}>Atualizando…</span>}</div>
        {schemas.data?.status === 'available' && schemas.data.items.length ? <><DatabaseSchemaTable schemas={schemas.data.items} sort={schemaSort} direction={schemaDirection} onSort={(field) => setSchemaParameters({ ...schemaParameters, sort: field, direction: schemaSort === field && schemaDirection === 'desc' ? 'asc' : 'desc', page: 1 })} onSelect={(schema) => { setSelectedSchema(schema); setSelectedTable(null); setTableParameters({ ...tableParameters, schema: schema.schema, page: 1 }); }} /><DatabasePagination page={schemas.data.page} pageSize={schemas.data.page_size} total={schemas.data.total} totalPages={schemas.data.total_pages} onPage={(page) => setSchemaParameters({ ...schemaParameters, page })} onPageSize={(pageSize) => setSchemaParameters({ ...schemaParameters, page: 1, pageSize })} /></> : <p className={explorerStyles.compactEmpty}>{schemas.error ?? schemas.data?.message ?? 'Aguardando primeira coleta do catálogo.'}</p>}
      </Panel>

      <Panel title={selectedSchema ? `Tabelas do banco ${selectedSchema.schema}` : 'Tabelas'} description={tables.data?.message ?? 'Aguardando catálogo'}>
        {selectedSchema && <div className={explorerStyles.detailsGrid}>{[
          ['Banco', selectedSchema.schema], ['Tabelas', formatNumber(selectedSchema.tables)], ['Dados', formatBytes(selectedSchema.data_bytes)],
          ['Índices', formatBytes(selectedSchema.index_bytes)], ['Total', formatBytes(selectedSchema.total_bytes)], ['Livre', formatBytes(selectedSchema.data_free_bytes)],
        ].map(([label, value]) => <div className={explorerStyles.card} key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>}
        {tables.data?.status === 'available' ? <DatabaseTablesExplorer data={tables.data} updating={tables.updating} parameters={tableParameters} schemas={schemaNames} onChange={(parameters) => { setTableParameters(parameters); if (parameters.schema !== selectedSchema?.schema) setSelectedSchema(null); }} onSelect={(schema, table) => setSelectedTable({ schema, table })} /> : <p className={explorerStyles.compactEmpty}>{tables.error ?? tables.data?.message ?? 'Aguardando primeira coleta do catálogo.'}</p>}
        {selectedTable && <DatabaseTableDetails schema={selectedTable.schema} table={selectedTable.table} onClose={() => setSelectedTable(null)} onQueryDetails={setSelectedDigest} />}
      </Panel>

      <Panel title='Atividade por tabela' description={tableActivity.data?.message ?? 'Consultando Performance Schema'}>
        {tableActivity.data?.status === 'available' ? <DatabaseTableActivity data={tableActivity.data} updating={tableActivity.updating} parameters={activityParameters} schemas={schemaNames} onChange={setActivityParameters} /> : <p className={explorerStyles.compactEmpty}>{tableActivity.error ?? tableActivity.data?.message ?? 'Aguardando consulta.'}</p>}
      </Panel>

      <Panel title='Conexões abertas' description={connections.data?.message ?? 'Aguardando process list'}>
        {connections.data?.status === 'available' ? <DatabaseConnectionsExplorer data={connections.data} updating={connections.updating} parameters={connectionParameters} onChange={setConnectionParameters} /> : <p className={explorerStyles.compactEmpty}>{connections.error ?? connections.data?.message ?? 'Aguardando primeira coleta.'}</p>}
      </Panel>

      <Panel title='Análise de queries' description={digests.data?.message ?? 'Consultando Performance Schema'}>
        {digests.data?.status === 'available' ? <DatabaseQueryExplorer data={digests.data} updating={digests.updating} parameters={digestParameters} schemas={schemaNames} onChange={setDigestParameters} onDetails={setSelectedDigest} /> : <p className={explorerStyles.compactEmpty}>{digests.error ?? digests.data?.message ?? 'Aguardando consulta.'}</p>}
        {selectedDigest && <DatabaseQueryDetails digest={selectedDigest} onClose={() => setSelectedDigest(null)} onTable={(schema, table) => { setSelectedDigest(null); setSelectedTable({ schema, table }); setTableParameters({ ...tableParameters, schema, page: 1 }); }} />}
      </Panel>

      <Panel title='Queries em execução' description='Por padrão, somente execução real; Sleep é sempre identificado como conexão ociosa.'>
        {currentQueries.data?.status === 'available' ? <DatabaseConnectionsExplorer data={currentQueries.data} updating={currentQueries.updating} parameters={currentQueryParameters} onChange={setCurrentQueryParameters} queriesOnly /> : <p className={explorerStyles.compactEmpty}>{currentQueries.error ?? currentQueries.data?.message ?? 'Aguardando primeira coleta.'}</p>}
      </Panel>
    </>}
  </PageContainer>;
}
