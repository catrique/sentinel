import test from 'node:test';
import assert from 'node:assert/strict';
import { filterSortApplications } from '../src/modules/applications/helpers/filter-sort-applications.ts';

const app = (id, overrides = {}) => ({
  id, name: id, status: 'online', domains: [], routes: [],
  requests_today: 0, popularity_requests_last_7_days: 0, ...overrides,
});

test('search matches domains and routes and does not mutate the source list', () => {
  const items = [app('api', { domains: ['api.example.test'] }), app('web', { routes: ['/shop'] })];
  assert.deepEqual(filterSortApplications(items, 'shop', 'all', 'popular').map((item) => item.id), ['web']);
  assert.deepEqual(items.map((item) => item.id), ['api', 'web']);
});

test('status filter distinguishes offline from unknown', () => {
  const items = [app('down', { status: 'offline' }), app('unclear', { status: 'unknown' })];
  assert.deepEqual(filterSortApplications(items, '', 'offline', 'popular').map((item) => item.id), ['down']);
  assert.deepEqual(filterSortApplications(items, '', 'unknown', 'popular').map((item) => item.id), ['unclear']);
});

test('zero traffic is real and missing telemetry sorts last in both directions', () => {
  const items = [app('missing', { requests_today: null, popularity_requests_last_7_days: null }), app('zero'), app('used', { requests_today: 12, popularity_requests_last_7_days: 24 })];
  assert.deepEqual(filterSortApplications(items, '', 'all', 'popular').map((item) => item.id), ['used', 'zero', 'missing']);
  assert.deepEqual(filterSortApplications(items, '', 'all', 'least').map((item) => item.id), ['zero', 'used', 'missing']);
});
