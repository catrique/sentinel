import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sortTableRows } from '../src/shared/components/DataTable/sort-table-rows.ts';

test('shared table sorting uses numeric values and keeps missing values last both ways', () => {
  const rows = [{ value: 12 }, { value: null }, { value: 3 }];
  const column = { key: 'value', label: 'Value', sortType: 'number', sortValue: (row) => row.value, render: () => null };
  assert.deepEqual(sortTableRows(rows, column, 'asc').map((row) => row.value), [3, 12, null]);
  assert.deepEqual(sortTableRows(rows, column, 'desc').map((row) => row.value), [12, 3, null]);
});

test('shared table sorting compares dates chronologically and text alphabetically', () => {
  const dates = [{ value: '2026-10-24T10:00:00Z' }, { value: '2026-10-23T10:00:00Z' }];
  const dateColumn = { key: 'value', label: 'Date', sortType: 'date', sortValue: (row) => row.value, render: () => null };
  assert.equal(sortTableRows(dates, dateColumn, 'asc')[0].value, '2026-10-23T10:00:00Z');
  const words = [{ value: 'zebra' }, { value: 'Árvore' }, { value: 'maçã' }];
  const textColumn = { key: 'value', label: 'Text', sortValue: (row) => row.value, render: () => null };
  assert.deepEqual(sortTableRows(words, textColumn, 'asc').map((row) => row.value), ['Árvore', 'maçã', 'zebra']);
});

test('application details unify coverage and keep uncovered days distinct from zero requests', () => {
  const page = readFileSync(new URL('../src/modules/applications/pages/ApplicationDetailsPage/ApplicationDetailsPage.tsx', import.meta.url), 'utf8');
  const chart = readFileSync(new URL('../src/modules/applications/components/DailyUsageChart/DailyUsageChart.tsx', import.meta.url), 'utf8');
  const chartStyles = readFileSync(new URL('../src/modules/applications/components/DailyUsageChart/DailyUsageChart.module.css', import.meta.url), 'utf8');
  assert.ok(page.includes("title='Cobertura e processos'"));
  for (const label of ['Status', 'Rota base', 'Runtime', 'Telemetria HTTP']) assert.ok(page.includes(`<span>${label}</span>`));
  assert.ok(!page.includes("title='Disponibilidade'"));
  assert.ok(!page.includes('Descoberta parcialmente'));
  assert.ok(chart.includes("value === null ?"));
  assert.ok(chart.includes("coverage_state === 'none'"));
  assert.ok(chart.includes("value === 0 ? styles.empty"));
  assert.ok(chart.includes("role='region'"));
  assert.ok(chartStyles.includes('overflow-x:auto'));
});

test('application detail keeps HTTP data panels visible and starts usage chart at latest covered day', () => {
  const page = readFileSync(new URL('../src/modules/applications/pages/ApplicationDetailsPage/ApplicationDetailsPage.tsx', import.meta.url), 'utf8');
  const chart = readFileSync(new URL('../src/modules/applications/components/DailyUsageChart/DailyUsageChart.tsx', import.meta.url), 'utf8');
  for (const title of ['Erros HTTP', 'Endpoints', 'Acessos recentes']) assert.ok(page.includes(`<Panel title='${title}'`));
  assert.ok(page.includes('sectionRows'));
  assert.ok(page.includes("day.coverage_state !== 'none'"));
  assert.ok(chart.includes('latestObserved'));
  assert.ok(chart.includes('scrollLeft = Math.max(0, target)'));
});

test('HTTP technical tables expose a sort value for every column', () => {
  const tablePaths = [
    '../src/modules/applications/components/ApplicationErrorsTable/ApplicationErrorsTable.tsx',
    '../src/modules/applications/components/EndpointTable/EndpointTable.tsx',
    '../src/modules/applications/components/ApplicationRecentAccessTable/ApplicationRecentAccessTable.tsx',
  ];
  for (const path of tablePaths) {
    const source = readFileSync(new URL(path, import.meta.url), 'utf8');
    assert.ok(source.includes('sortable'));
    assert.equal((source.match(/\bkey:/g) ?? []).length, (source.match(/\bsortValue:/g) ?? []).length);
  }
});
