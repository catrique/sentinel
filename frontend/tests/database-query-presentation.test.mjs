import test from 'node:test';
import assert from 'node:assert/strict';
import { formatSqlDateTime, formatSqlDuration, sortSqlDigests, sqlEndpointExplanation, sqlOrigin } from '../src/modules/database/helpers/database-format.ts';

const digest = (overrides = {}) => ({
  schema: 'app', digest: 'digest', query: 'SELECT ? FROM orders', statement_type: 'SELECT',
  transactional: false, origin: 'unidentified', source_application: null,
  source_identification_method: 'not_identified', source_confidence: 'none', endpoint: 'Não identificado',
  high_cost: false, executions: 4, timing: { average_ms: 3.64, total_ms: 14.56, max_ms: 5 },
  rows: { examined: 10, sent: 4 }, errors: 0, warnings: 0, first_seen: null,
  last_seen: '2026-10-23T14:55:01+00:00', last_execution_at: '2026-10-23T14:55:01+00:00',
  ...overrides,
});

test('ranking favors average duration while keeping accumulated duration available', () => {
  const highAverage = digest({ digest: 'slow', timing: { average_ms: 200, total_ms: 400, max_ms: 300 } });
  const highTotal = digest({ digest: 'busy', timing: { average_ms: 10, total_ms: 20_000, max_ms: 15 } });
  assert.deepEqual(sortSqlDigests([highTotal, highAverage], 'average_ms', 'desc').map((item) => item.digest), ['slow', 'busy']);
  assert.deepEqual(sortSqlDigests([highTotal, highAverage], 'total_ms', 'desc').map((item) => item.digest), ['busy', 'slow']);
  assert.equal(formatSqlDuration(highAverage.timing.average_ms), '200 ms');
  assert.equal(formatSqlDuration(highTotal.timing.total_ms), '20 s');
});

test('duration uses milliseconds or seconds without rounding away useful precision', () => {
  assert.equal(formatSqlDuration(3.641), '3,641 ms');
  assert.equal(formatSqlDuration(1_234.567), '1,234567 s');
  assert.equal(formatSqlDuration(0), '0 ms');
  assert.equal(formatSqlDuration(null), '—');
});

test('SQL timestamps use Sao Paulo regardless of the browser timezone', () => {
  assert.equal(formatSqlDateTime('2026-10-23T14:55:01+00:00'), '23/10/2026, 11:55:01');
  assert.equal(formatSqlDateTime('2026-10-23T11:55:01-03:00'), '23/10/2026, 11:55:01');
  assert.equal(formatSqlDateTime('2026-10-23T11:55:01'), '—');
});

test('origin labels and detail explanations reflect the payload evidence', () => {
  const confirmed = sqlOrigin(digest({ source_application: 'Pedidos', source_confidence: 'high', source_identification_method: 'connection' }));
  assert.equal(confirmed.label, 'Origem confirmada: Pedidos');
  assert.equal(confirmed.confidence, 'alta');
  assert.equal(confirmed.method, 'Conexão');
  const probable = sqlOrigin(digest({ origin: 'sentinel', source_identification_method: 'query_signature', source_confidence: 'low' }));
  assert.equal(probable.label, 'Origem provável: Sentinel');
  assert.equal(probable.method, 'Assinatura SQL');
  assert.equal(probable.confidence, 'baixa');
  assert.match(probable.explanation, /não foi confirmada por conexão, endpoint/);
  const unconfirmed = sqlOrigin(digest());
  assert.equal(unconfirmed.label, 'Origem não confirmada');
  assert.equal(unconfirmed.method, 'Sem evidência suficiente');
  assert.match(unconfirmed.explanation, /Não há evidência suficiente/);
  assert.match(sqlEndpointExplanation('Não identificado'), /não atribui endpoint apenas por coincidência de horário/);
  assert.equal(sqlEndpointExplanation('/pedidos'), 'Endpoint informado: /pedidos');
});
