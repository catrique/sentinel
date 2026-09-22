import { useEffect, useMemo, useState } from 'react';
import { analyticsFilterOptions, filterEndpoints, filterErrors, paginateAnalytics, sortEndpoints, sortErrors } from '../helpers/explore-request-analytics';
import { DEFAULT_ENDPOINT_SORT, DEFAULT_ERROR_SORT, INITIAL_ENDPOINT_FILTERS, INITIAL_ERROR_FILTERS,
  type EndpointFiltersState, type EndpointSortField, type ErrorFiltersState, type ErrorSortField } from '../models/request-analytics.model';
import type { RequestPageSize } from '../models/request-explorer.model';
import type { EndpointStatistic } from '../queries/get-endpoint-statistics/get-endpoint-statistics.model';
import type { RequestErrorStatistic } from '../queries/get-request-errors/get-request-errors.model';

const EMPTY_ENDPOINTS: readonly EndpointStatistic[] = [];
const EMPTY_ERRORS: readonly RequestErrorStatistic[] = [];

function useAnalyticsPagination<T>(rows: readonly T[]) {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<RequestPageSize>(25);
  const pagination = useMemo(() => paginateAnalytics(rows, page, pageSize), [rows, page, pageSize]);
  const { pageCount } = pagination;
  // Persist the clamp so a later poll cannot unexpectedly jump to an old page.
  useEffect(() => { setPage((current) => Math.min(current, pageCount)); }, [pageCount]);
  return {
    ...pagination, pageSize,
    resetPage: () => setPage(1),
    changePage: (next: number) => setPage(Math.max(1, Math.min(next, pageCount))),
    changePageSize: (size: RequestPageSize) => { setPageSize(size); setPage(1); },
  };
}

export function useEndpointAnalytics(rows: readonly EndpointStatistic[] = EMPTY_ENDPOINTS) {
  const [filters, setFilters] = useState(INITIAL_ENDPOINT_FILTERS);
  const [sort, setSort] = useState(DEFAULT_ENDPOINT_SORT);
  const options = useMemo(() => analyticsFilterOptions(rows, filters), [rows, filters]);
  const filtered = useMemo(() => filterEndpoints(rows, filters), [rows, filters]);
  const ordered = useMemo(() => sortEndpoints(filtered, sort), [filtered, sort]);
  const pagination = useAnalyticsPagination(ordered);
  function updateFilters(next: EndpointFiltersState) { setFilters(next); pagination.resetPage(); }
  function changeSort(field: EndpointSortField) {
    setSort((current) => ({ field, direction: current.field === field && current.direction === 'asc' ? 'desc' : 'asc' }));
    pagination.resetPage();
  }
  return {
    ...pagination, filters, sort, options, changeSort, updateFilters,
    total: rows.length, filteredTotal: filtered.length,
    activeCount: [filters.search, filters.applicationId, filters.method, filters.error, filters.latency].filter((value) => value.trim()).length,
    resetFilters: () => updateFilters(INITIAL_ENDPOINT_FILTERS),
  };
}

export function useErrorAnalytics(rows: readonly RequestErrorStatistic[] = EMPTY_ERRORS) {
  const [filters, setFilters] = useState(INITIAL_ERROR_FILTERS);
  const [sort, setSort] = useState(DEFAULT_ERROR_SORT);
  const options = useMemo(() => ({ ...analyticsFilterOptions(rows, filters),
    statuses: [...new Set([...rows.map((row) => row.status), Number(filters.status)].filter((value) => value >= 400 && value < 600))].sort((a, b) => a - b),
  }), [rows, filters]);
  const filtered = useMemo(() => filterErrors(rows, filters), [rows, filters]);
  const ordered = useMemo(() => sortErrors(filtered, sort), [filtered, sort]);
  const pagination = useAnalyticsPagination(ordered);
  function updateFilters(next: ErrorFiltersState) { setFilters(next); pagination.resetPage(); }
  function changeSort(field: ErrorSortField) {
    setSort((current) => ({ field, direction: current.field === field && current.direction === 'asc' ? 'desc' : 'asc' }));
    pagination.resetPage();
  }
  return {
    ...pagination, filters, sort, options, changeSort, updateFilters,
    total: rows.length, filteredTotal: filtered.length,
    activeCount: [filters.search, filters.applicationId, filters.method, filters.status].filter((value) => value.trim()).length,
    resetFilters: () => updateFilters(INITIAL_ERROR_FILTERS),
  };
}
