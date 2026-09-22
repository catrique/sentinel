import { useEffect, useMemo, useState } from 'react';
import { filterRequests, getActiveRequestFilters, requestApplicationKey } from '../helpers/filter-requests';
import { sortRequests } from '../helpers/sort-requests';
import {
  DEFAULT_REQUEST_SORT,
  INITIAL_EXPLORER_FILTERS,
  type RequestFiltersState,
  type RequestPageSize,
  type RequestSortField,
} from '../models/request-explorer.model';
import type { RecentRequest } from '../queries/get-recent-requests/get-recent-requests.model';
import { useDebouncedValue } from './use-debounced-value';

const EMPTY_REQUESTS: readonly RecentRequest[] = [];

export function useFilteredRequests(records: readonly RecentRequest[] = EMPTY_REQUESTS) {
  const [filters, setFilters] = useState(INITIAL_EXPLORER_FILTERS);
  const [sort, setSort] = useState(DEFAULT_REQUEST_SORT);
  const [pageSize, setPageSize] = useState<RequestPageSize>(50);
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebouncedValue(filters.search, 250);
  // Clearing search (including "Limpar filtros") takes effect immediately.
  const search = filters.search.trim() ? debouncedSearch : '';
  const { applicationId, method, status, ip, endpoint, latencyRange } = filters;
  const appliedFilters = useMemo(() => ({ search, applicationId, method, status, ip, endpoint, latencyRange }),
    [search, applicationId, method, status, ip, endpoint, latencyRange]);

  useEffect(() => { setPage(1); }, [search]);

  const options = useMemo(() => {
    const applications = new Map(records.map((record) => [requestApplicationKey(record), record.application]));
    if (filters.applicationId && !applications.has(filters.applicationId)) {
      applications.set(filters.applicationId, `${filters.applicationId.slice(filters.applicationId.indexOf(':') + 1)} (fora da amostra)`);
    }
    return {
      applications: [...applications].map(([value, label]) => ({ value, label }))
        .sort((a, b) => a.label.localeCompare(b.label, 'pt-BR')),
      methods: [...new Set([...records.map((record) => record.method), filters.method].filter(Boolean))].sort(),
      statusCodes: [...new Set(records.map((record) => record.status))].sort((a, b) => a - b),
    };
  }, [records, filters.applicationId, filters.method]);

  const processed = useMemo(() => sortRequests(filterRequests(records, appliedFilters), sort),
    [records, appliedFilters, sort]);
  const activeFilters = useMemo(() => getActiveRequestFilters(filters, options.applications), [filters, options.applications]);
  const pageCount = Math.max(1, Math.ceil(processed.length / pageSize));
  const currentPage = Math.min(page, pageCount);

  function updateFilters(next: RequestFiltersState) {
    setFilters(next);
    setPage(1);
  }

  function changeSort(field: RequestSortField) {
    setSort((current) => ({
      field,
      direction: current.field === field && current.direction === 'asc' ? 'desc' : 'asc',
    }));
    setPage(1);
  }

  return {
    filters, sort, pageSize, pageCount, currentPage, activeFilters, options,
    total: records.length,
    filteredTotal: processed.length,
    records: processed.slice((currentPage - 1) * pageSize, currentPage * pageSize),
    updateFilters,
    resetFilters: () => updateFilters(INITIAL_EXPLORER_FILTERS),
    removeFilter: (key: keyof RequestFiltersState) => updateFilters({ ...filters, [key]: '' }),
    changeSort,
    changePage: (next: number) => setPage(Math.max(1, Math.min(next, pageCount))),
    changePageSize: (size: RequestPageSize) => { setPageSize(size); setPage(1); },
  };
}
