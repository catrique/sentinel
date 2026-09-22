import assert from 'node:assert/strict';
import test from 'node:test';
import { filterEndpoints, filterErrors, sortEndpoints, sortErrors, paginateAnalytics } from '../src/modules/requests/helpers/explore-request-analytics.ts';
import { INITIAL_ENDPOINT_FILTERS, INITIAL_ERROR_FILTERS } from '../src/modules/requests/models/request-analytics.model.ts';

const endpoint = (values = {}) => ({ application_id: 'example', application_name: 'Sistema Exemplo', method: 'GET',
  endpoint: '/items', requests: 10, average_ms: 20, p50_ms: 10, p90_ms: 20, p95_ms: 30, p99_ms: 50, max_ms: 100,
  '4xx': 0, '5xx': 0, error_rate_percent: 0, ...values });
const error = (values = {}) => ({ application_id: 'example', application_name: 'Sistema Exemplo', method: 'GET',
  endpoint: '/items', status: 500, count: 10, last_seen: '2026-09-22T14:00:00Z', average_latency_ms: 20, ...values });

test('endpoint filters combine system, method, errors, P95 and search', () => {
  const rows = [endpoint(), endpoint({ method: 'POST', '5xx': 2, p95_ms: 500 }), endpoint({ application_id: null })];
  const filters = { ...INITIAL_ENDPOINT_FILTERS, applicationId: 'id:example', method: 'POST', error: '5xx', latency: '500to1000', search: 'EXEMPLO' };
  assert.deepEqual(filterEndpoints(rows, filters), [rows[1]]);
  assert.equal(filterEndpoints(rows, { ...INITIAL_ENDPOINT_FILTERS, error: 'success' }).length, 2);
  for (const [value, range] of [[49, 'under50'], [50, '50to100'], [100, '100to300'], [300, '300to500'], [500, '500to1000'], [1000, '500to1000'], [1001, 'over1000']]) {
    assert.equal(filterEndpoints([endpoint({ p95_ms: value })], { ...INITIAL_ENDPOINT_FILTERS, latency: range }).length, 1);
  }
});

test('P95 sorting is numeric and does not mutate received data', () => {
  const rows = [endpoint({ p95_ms: 90 }), endpoint({ p95_ms: 1000 }), endpoint({ p95_ms: 9 })];
  assert.deepEqual(sortEndpoints(rows, { field: 'p95_ms', direction: 'asc' }).map((row) => row.p95_ms), [9, 90, 1000]);
  assert.deepEqual(sortEndpoints(rows, { field: 'p95_ms', direction: 'desc' }).map((row) => row.p95_ms), [1000, 90, 9]);
  assert.equal(rows[0].p95_ms, 90);
});

test('pagination follows filtering/sorting and clamps after polling shrinks the list', () => {
  const rows = Array.from({ length: 87 }, (_, index) => endpoint({ requests: index, endpoint: `/items/${index}` }));
  const ordered = sortEndpoints(filterEndpoints(rows, INITIAL_ENDPOINT_FILTERS), { field: 'requests', direction: 'desc' });
  assert.equal(paginateAnalytics(ordered, 1, 25).items[0].requests, 86);
  assert.equal(paginateAnalytics(ordered, 4, 25).items.length, 12);
  assert.equal(paginateAnalytics(ordered.slice(0, 30), 4, 25).currentPage, 2);
  assert.deepEqual(paginateAnalytics([], 3, 25), { pageCount: 1, currentPage: 1, items: [] });
});

test('error filters support status family, specific code and searchable fields', () => {
  const rows = [error({ status: 404 }), error({ status: 503, method: 'POST' }), error({ status: 500 })];
  assert.equal(filterErrors(rows, { ...INITIAL_ERROR_FILTERS, status: '4xx' }).length, 1);
  assert.equal(filterErrors(rows, { ...INITIAL_ERROR_FILTERS, status: '5xx' }).length, 2);
  assert.deepEqual(filterErrors(rows, { ...INITIAL_ERROR_FILTERS, status: '503', search: 'post' }), [rows[1]]);
  assert.deepEqual(filterErrors(rows, { ...INITIAL_ERROR_FILTERS, search: '404' }), [rows[0]]);
});

test('last occurrence sorting compares timestamps including timezone offsets', () => {
  const rows = [error({ last_seen: '2026-09-22T12:00:00-03:00' }), error({ last_seen: '2026-09-22T14:00:00Z' })];
  assert.deepEqual(sortErrors(rows, { field: 'last_seen', direction: 'desc' }), rows);
  assert.deepEqual(sortErrors(rows, { field: 'last_seen', direction: 'asc' }), [...rows].reverse());
});
