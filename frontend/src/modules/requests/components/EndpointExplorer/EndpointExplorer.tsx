import { useEndpointAnalytics } from '../../hooks/use-request-analytics';
import { ENDPOINT_ERROR_OPTIONS, ENDPOINT_LATENCY_OPTIONS, type EndpointErrorFilter, type EndpointLatencyFilter } from '../../models/request-analytics.model';
import type { EndpointStatistics } from '../../queries/get-endpoint-statistics/get-endpoint-statistics.model';
import { EndpointStatisticsTable } from '../EndpointStatisticsTable/EndpointStatisticsTable';
import { AnalyticsFilters } from '../RequestAnalytics/AnalyticsFilters';
import { AnalyticsPanel } from '../RequestAnalytics/AnalyticsPanel';
import { RequestPagination } from '../RequestPagination/RequestPagination';

export function EndpointExplorer({ data }: { data: EndpointStatistics | null }) {
  const explorer = useEndpointAnalytics(data?.items);
  const { filters, updateFilters } = explorer;
  return <AnalyticsPanel kind='endpoints' metadata={data} total={explorer.total} filteredTotal={explorer.filteredTotal}
    filters={<AnalyticsFilters value={filters} onChange={updateFilters} onReset={explorer.resetFilters}
      activeCount={explorer.activeCount} searchLabel='Buscar endpoint' {...explorer.options}>
      <label>Erro<select value={filters.error} onChange={(event) => updateFilters({ ...filters, error: event.target.value as EndpointErrorFilter })}>
        {ENDPOINT_ERROR_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
      </select></label>
      <label>Latência P95<select value={filters.latency} onChange={(event) => updateFilters({ ...filters, latency: event.target.value as EndpointLatencyFilter })}>
        {ENDPOINT_LATENCY_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
      </select></label>
    </AnalyticsFilters>}
    pagination={<RequestPagination page={explorer.currentPage} pageCount={explorer.pageCount} pageSize={explorer.pageSize}
      total={explorer.filteredTotal} itemLabel='endpoints' onPageChange={explorer.changePage} onPageSizeChange={explorer.changePageSize} />}>
    <EndpointStatisticsTable items={explorer.items} page={explorer.currentPage} sort={explorer.sort} onSort={explorer.changeSort} />
  </AnalyticsPanel>;
}
