import { useState } from 'react';
import { Search } from 'lucide-react';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { ApplicationSummary } from '../../components/ApplicationSummary/ApplicationSummary';
import { ApplicationTable } from '../../components/ApplicationTable/ApplicationTable';
import { applicationsMock } from '../../mocks/applications.mock';
import styles from './ApplicationsPage.module.css';

export function ApplicationsPage() {
  const [search, setSearch] = useState('');
  const filtered = applicationsMock.filter((app) =>
    app.name
      .toLocaleLowerCase('pt-BR')
      .includes(search.toLocaleLowerCase('pt-BR')),
  );
  return (
    <PageContainer
      title='Sistemas'
      description='Disponibilidade, desempenho e recursos de cada aplicação.'
    >
      <div className={styles.toolbar}>
        <ApplicationSummary applications={applicationsMock} />
        <label className={styles.search}>
          <Search size={15} aria-hidden='true' />
          <input
            aria-label='Buscar sistema'
            placeholder='Buscar sistema...'
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
      </div>
      <ApplicationTable applications={filtered} />
    </PageContainer>
  );
}
