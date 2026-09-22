import { Search } from 'lucide-react';
import { useState } from 'react';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { ApplicationSummary } from '../../components/ApplicationSummary/ApplicationSummary';
import { ApplicationTable } from '../../components/ApplicationTable/ApplicationTable';
import { useApplications } from '../../hooks/use-applications';
import styles from './ApplicationsPage.module.css';

export function ApplicationsPage() {
  const [search, setSearch] = useState('');
  const { applications, error } = useApplications();
  const filtered = (applications ?? []).filter((app) =>
    app.name
      .toLocaleLowerCase('pt-BR')
      .includes(search.toLocaleLowerCase('pt-BR')),
  );

  return (
    <PageContainer
      title='Sistemas'
      description='Disponibilidade, desempenho e recursos de cada aplicação.'
    >
      {error && <p className={styles.error}>{error}</p>}
      {!applications ? (
        error ? (
          <EmptyState title='Sistemas indisponíveis' description={error} />
        ) : (
          <LoadingState message='Consultando sistemas configurados...' />
        )
      ) : (
        <>
          <div className={styles.toolbar}>
            <ApplicationSummary applications={applications} />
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
          {applications.length ? (
            <ApplicationTable applications={filtered} />
          ) : (
            <EmptyState
              title='Nenhum sistema configurado'
              description='Adicione aplicações habilitadas ao apps.yml deste servidor.'
            />
          )}
        </>
      )}
    </PageContainer>
  );
}
