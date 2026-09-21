import { useState } from 'react';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { SectionHeader } from '../../../../shared/components/SectionHeader/SectionHeader';
import { RequestFilters } from '../../components/RequestFilters/RequestFilters';
import { RequestTable } from '../../components/RequestTable/RequestTable';
import { initialRequestFilters, requestsMock } from '../../mocks/requests.mock';
import styles from './RequestsPage.module.css';

export function RequestsPage() {
  const [filters, setFilters] = useState(initialRequestFilters);
  const records = requestsMock.records.filter(
    (row) =>
      (!filters.application || row.application === filters.application) &&
      (!filters.method || row.method === filters.method) &&
      (!filters.status || String(row.status) === filters.status) &&
      row.endpoint.toLowerCase().includes(filters.endpoint.toLowerCase()) &&
      row.ip.includes(filters.ip) &&
      row.minutesAgo < Number(filters.period),
  );
  return (
    <PageContainer
      title='Requisições'
      description='Explore o tráfego HTTP, a latência e os códigos de resposta.'
    >
      <MetricGrid metrics={requestsMock.metrics} />
      <RequestFilters
        value={filters}
        onChange={setFilters}
        onReset={() => setFilters(initialRequestFilters)}
        records={requestsMock.records}
      />
      <section className={styles.results}>
        <SectionHeader
          title='Registro de requisições'
          description='Filtros aplicados apenas à amostra demonstrativa'
          action={<span>{records.length} registros</span>}
        />
        <RequestTable records={records} />
      </section>
    </PageContainer>
  );
}
