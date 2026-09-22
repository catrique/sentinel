import { useErrorAnalytics } from '../../hooks/use-request-analytics';
import type { ErrorStatusFilter } from '../../models/request-analytics.model';
import type { RequestErrors } from '../../queries/get-request-errors/get-request-errors.model';
import { AnalyticsFilters } from '../RequestAnalytics/AnalyticsFilters';
import { AnalyticsPanel } from '../RequestAnalytics/AnalyticsPanel';
import { RequestErrorsTable } from '../RequestErrorsTable/RequestErrorsTable';
import { RequestPagination } from '../RequestPagination/RequestPagination';

export function ErrorExplorer({ data }: { data: RequestErrors | null }) {
  const explorer = useErrorAnalytics(data?.items);
  const { filters, updateFilters } = explorer;
  return <AnalyticsPanel kind='errors' metadata={data} total={explorer.total} filteredTotal={explorer.filteredTotal}
    filters={<AnalyticsFilters value={filters} onChange={updateFilters} onReset={explorer.resetFilters}
      activeCount={explorer.activeCount} searchLabel='Buscar erro/endpoint' applications={explorer.options.applications} methods={explorer.options.methods}>
      <label>Status<select value={filters.status} onChange={(event) => updateFilters({ ...filters, status: event.target.value as ErrorStatusFilter })}>
        <option value=''>Todos os status</option><option value='4xx'>4xx</option><option value='5xx'>5xx</option>
        {explorer.options.statuses.map((status) => <option key={status} value={status}>{status}</option>)}
      </select></label>
    </AnalyticsFilters>}
    pagination={<RequestPagination page={explorer.currentPage} pageCount={explorer.pageCount} pageSize={explorer.pageSize}
      total={explorer.filteredTotal} itemLabel='erros' onPageChange={explorer.changePage} onPageSizeChange={explorer.changePageSize} />}>
    <RequestErrorsTable items={explorer.items} page={explorer.currentPage} sort={explorer.sort} onSort={explorer.changeSort} />
  </AnalyticsPanel>;
}
