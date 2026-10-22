import { Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useHostContext } from '../../../../core/hosts/HostContext';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { ApplicationSummary } from '../../components/ApplicationSummary/ApplicationSummary';
import { ApplicationTable } from '../../components/ApplicationTable/ApplicationTable';
import { filterSortApplications } from '../../helpers/filter-sort-applications';
import type { ApplicationQuickFilter, ApplicationSort } from '../../helpers/filter-sort-applications';
import { useApplications } from '../../hooks/use-applications';
import styles from './ApplicationsPage.module.css';

export function ApplicationsPage() {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('all');
  const [quickFilter, setQuickFilter] = useState<ApplicationQuickFilter>('all');
  const [sort, setSort] = useState<ApplicationSort>('popular');
  const { applications, error } = useApplications();
  const { selected, snapshot, error: hostError } = useHostContext();
  const source = selected?.mode === 'agent' ? (snapshot?.applications ?? null) : applications;
  const filtered = useMemo(() => filterSortApplications(source ?? [], search, status, sort, quickFilter), [source, search, status, sort, quickFilter]);

  return <PageContainer title='Aplicações' description='Serviços descobertos, cobertura de monitoramento e uso HTTP.'>
    {(error || hostError) && <p className={styles.error}>{hostError ?? error}</p>}
    {selected?.mode === 'agent' && <p className={styles.notice}>Host remoto · detalhes completos estão disponíveis no Sentinel Agent.</p>}
    {!source ? (error || hostError ? <EmptyState title='Aplicacoes indisponiveis' description={hostError ?? error ?? 'Falha na consulta.'} /> : <LoadingState message='Descobrindo aplicacoes...' />) : <>
      <ApplicationSummary applications={source} />
      <div className={styles.toolbar}>
        <label className={styles.search}><Search size={15} aria-hidden='true' /><input aria-label='Buscar aplicação' placeholder='Buscar por nome, domínio, rota ou fonte' value={search} onChange={(event) => setSearch(event.target.value)} /></label>
        <label className={styles.control}>Status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value='all'>Todos</option><option value='online'>Online</option><option value='degraded'>Degradado</option><option value='offline'>Offline</option><option value='partial'>Descoberta parcial</option><option value='not_monitored'>Somente descoberta</option></select></label>
        <label className={styles.control}>Cobertura<select value={quickFilter} onChange={(event) => setQuickFilter(event.target.value as ApplicationQuickFilter)}><option value='all'>Todas</option><option value='with-http'>Com telemetria HTTP</option><option value='without-http'>Sem telemetria HTTP</option><option value='with-runtime'>Com runtime</option><option value='without-runtime'>Sem runtime</option><option value='uncorrelated'>Não correlacionadas</option></select></label>
        <label className={styles.control}>Ordenar<select value={sort} onChange={(event) => setSort(event.target.value as ApplicationSort)}><option value='popular'>Mais usadas · 7 dias</option><option value='least'>Menos usadas · 7 dias</option><option value='requests'>Requisições hoje</option></select></label>
      </div>
      {source.length === 0 ? <EmptyState title='Nenhuma aplicação descoberta' description='Aguardando sinais de PM2, Nginx, Docker ou systemd.' /> : filtered.length ? <ApplicationTable applications={filtered} detailsAvailable={selected?.mode !== 'agent'} /> : <EmptyState title='Nenhuma aplicação corresponde aos filtros' description='Altere a busca, o status ou a cobertura.' />}
    </>}
  </PageContainer>;
}
