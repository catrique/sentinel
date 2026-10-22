import test from 'node:test';
import assert from 'node:assert/strict';
import { filterSortApplications } from '../src/modules/applications/helpers/filter-sort-applications.ts';

const app = (id, overrides = {}) => ({
  id, name: id, type: 'application', status: 'online', runtime_status: 'online', domains: [], routes: [],
  requests_today: 0, popularity_requests_last_7_days: 0, ...overrides,
});

test('search matches domains and routes and does not mutate the source list', () => {
  const items = [app('api', { domains: ['api.example.test'] }), app('web', { routes: ['/shop'] })];
  assert.deepEqual(filterSortApplications(items, 'shop', 'all', 'popular').map((item) => item.id), ['web']);
  assert.deepEqual(items.map((item) => item.id), ['api', 'web']);
});

test('status filter distinguishes confirmed runtime state from unknown', () => {
  const items = [app('down', { status: 'offline', runtime_status: 'offline' }), app('unclear', { status: 'unknown', runtime_status: 'unknown' })];
  assert.deepEqual(filterSortApplications(items, '', 'offline', 'popular').map((item) => item.id), ['down']);
  assert.deepEqual(filterSortApplications(items, '', 'unknown', 'popular').map((item) => item.id), ['unclear']);
});

test('zero traffic is real and missing telemetry sorts last in both directions', () => {
  const items = [app('missing', { requests_today: null, popularity_requests_last_7_days: null }), app('zero'), app('used', { requests_today: 12, popularity_requests_last_7_days: 24 })];
  assert.deepEqual(filterSortApplications(items, '', 'all', 'popular').map((item) => item.id), ['used', 'zero', 'missing']);
  assert.deepEqual(filterSortApplications(items, '', 'all', 'least').map((item) => item.id), ['zero', 'used', 'missing']);
});

test('quick coverage filters distinguish runtime, HTTP and uncorrelated discoveries', () => {
  const items = [
    app('ready', { runtime_status: 'online', request_telemetry_status: 'active', type: 'application', correlation_state: 'fully_correlated' }),
    app('no-http', { runtime_status: 'online', request_telemetry_status: 'unavailable', type: 'application', correlation_state: 'runtime_only' }),
    app('route', { runtime_status: 'not_detected', request_telemetry_status: 'active', type: 'orphan_route', correlation_state: 'route_only' }),
  ];
  const ids = (filter) => filterSortApplications(items, '', 'all', 'popular', filter).map((item) => item.id);
  assert.deepEqual(ids('with-http'), ['ready']);
  assert.deepEqual(ids('without-http'), ['no-http']);
  assert.deepEqual(ids('with-runtime'), ['ready', 'no-http']);
  assert.deepEqual(ids('without-runtime'), []);
  assert.deepEqual(ids('uncorrelated'), ['no-http']);
});

test('diagnostic discoveries never enter primary application results', () => {
  const items = [app('real'), app('regex', { type: 'technical_pattern' }), app('orphan', { type: 'orphan_route' })];
  assert.deepEqual(filterSortApplications(items, '', 'all', 'popular').map((item) => item.id), ['real']);
});

test('confirmed offline and degraded apps rank ahead of operational apps', () => {
  const items = [
    app('busy', { runtime_status: 'online', popularity_requests_last_7_days: 900 }),
    app('degraded', { runtime_status: 'degraded', popularity_requests_last_7_days: 5 }),
    app('down', { runtime_status: 'offline', popularity_requests_last_7_days: 1 }),
  ];
  assert.deepEqual(filterSortApplications(items, '', 'all', 'popular').map((item) => item.id), ['down', 'degraded', 'busy']);
});
