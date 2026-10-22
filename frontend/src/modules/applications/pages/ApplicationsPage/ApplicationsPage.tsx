import { Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useHostContext } from '../../../../core/hosts/HostContext';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { ApplicationSummary } from '../../components/ApplicationSummary/ApplicationSummary';
import { ApplicationTable } from '../../components/ApplicationTable/ApplicationTable';
import { filterSortApplications } from '../../helpers/filter-sort-applications';
import { useApplications } from '../../hooks/use-applications';
import styles from './ApplicationsPage.module.css';

type SortMode = 'popular' | 'least' | 'requests';

export function ApplicationsPage() {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('all');
  const [sort, setSort] = useState<SortMode>('popular');
  const { applications, error } = useApplications();
  const { selected, snapshot, error: hostError } = useHostContext();
  const source = selected?.mode === 'agent' ? snapshot?.applications ?? null : applications;
  const filtered = useMemo(() => filterSortApplications(source ?? [], search, status, sort), [source, search, status, sort]);

  return <PageContainer title='Aplicações' description='Serviços descobertos automaticamente, disponibilidade e uso HTTP.'>
    {(error || hostError) && <p className={styles.error}>{hostError ?? error}</p>}
    {selected?.mode === 'agent' && <p className={styles.notice}>Host remoto · detalhes completos disponíveis apenas no host local.</p>}
    {!source ? (error || hostError ? <EmptyState title='Aplicações indisponíveis' description={hostError ?? error ?? 'Falha de coleta.'} /> : <LoadingState message='Descobrindo aplicações…' />) : <>
      <div className={styles.toolbar}>
        <ApplicationSummary applications={source} />
        <label className={styles.search}><Search size={15} aria-hidden='true' /><input aria-label='Buscar aplicação' placeholder='Buscar por nome, domínio ou rota' value={search} onChange={(event) => setSearch(event.target.value)} /></label>
        <label className={styles.control}>Status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value='all'>Todos</option><option value='online'>Online</option><option value='degraded'>Degradado</option><option value='offline'>Offline</option><option value='unknown'>Desconhecido</option></select></label>
        <label className={styles.control}>Ordenar<select value={sort} onChange={(event) => setSort(event.target.value as SortMode)}><option value='popular'>Mais utilizadas · 7 dias</option><option value='least'>Menos utilizadas · 7 dias</option><option value='requests'>Requisições hoje</option></select></label>
      </div>
      {source.length === 0 ? <EmptyState title='Nenhuma aplicação descoberta' description='Aguardando descoberta por PM2, Nginx, Docker ou systemd.' /> : filtered.length ? <ApplicationTable applications={filtered} detailsAvailable={selected?.mode !== 'agent'} /> : <EmptyState title='Nenhuma aplicação corresponde aos filtros' description='Altere a busca ou o filtro de status.' />}
    </>}
  </PageContainer>;
}
