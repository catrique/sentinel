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

const diagnosticName = (type: string) => type === 'orphan_route' ? 'Rota órfã'
  : type === 'static_pattern' ? 'Recurso estático'
  : type === 'technical_pattern' ? 'Padrão técnico' : 'Descoberta ambígua';

export function ApplicationsPage() {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('all');
  const [quickFilter, setQuickFilter] = useState<ApplicationQuickFilter>('all');
  const [sort, setSort] = useState<ApplicationSort>('popular');
  const { applications, error, diagnostics, diagnosticsError } = useApplications();
  const { selected, snapshot, error: hostError } = useHostContext();
  const source = selected?.mode === 'agent' ? snapshot?.applications ?? null : applications;
  const realApplications = useMemo(() => (source ?? []).filter((item) => item.type === 'application'), [source]);
  const filtered = useMemo(() => filterSortApplications(realApplications, search, status, sort, quickFilter), [realApplications, search, status, sort, quickFilter]);

  return <PageContainer title='Aplicações' description='Aplicações identificadas por runtime e publicação HTTP.'>
    {(error || hostError) && <p className={styles.error}>{hostError ?? error}</p>}
    {selected?.mode === 'agent' && <p className={styles.notice}>Host remoto · diagnóstico detalhado ainda não está incluído no snapshot do agente.</p>}
    {!source ? (error || hostError ? <EmptyState title='Aplicações indisponíveis' description={hostError ?? error ?? 'Falha na consulta.'} /> : <LoadingState message='Descobrindo aplicações…' />) : <>
      <ApplicationSummary applications={realApplications} />
      <div className={styles.toolbar}>
        <label className={styles.search}><Search size={15} aria-hidden='true' /><input aria-label='Buscar aplicação' placeholder='Buscar nome, domínio, rota ou runtime' value={search} onChange={(event) => setSearch(event.target.value)} /></label>
        <label className={styles.control}>Status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value='all'>Todos</option><option value='offline'>Offline confirmado</option><option value='degraded'>Degradado</option><option value='online'>Online</option><option value='unknown'>Não verificável</option></select></label>
        <label className={styles.control}>HTTP<select value={quickFilter} onChange={(event) => setQuickFilter(event.target.value as ApplicationQuickFilter)}><option value='all'>Todas</option><option value='with-http'>Com telemetria</option><option value='without-http'>Sem telemetria</option><option value='with-runtime'>Com runtime</option><option value='without-runtime'>Sem runtime</option><option value='uncorrelated'>Correlação parcial</option></select></label>
        <label className={styles.control}>Uso<select value={sort} onChange={(event) => setSort(event.target.value as ApplicationSort)}><option value='popular'>Mais utilizadas · 7 dias</option><option value='least'>Menos utilizadas · 7 dias</option><option value='requests'>Requisições hoje</option></select></label>
      </div>
      {filtered.length ? <ApplicationTable applications={filtered} detailsAvailable={selected?.mode !== 'agent'} />
        : <EmptyState title={realApplications.length ? 'Nenhuma aplicação corresponde aos filtros' : 'Nenhuma aplicação identificada'} description={realApplications.length ? 'Altere busca ou filtros.' : 'Nenhum sinal confiável de aplicação foi encontrado.'} />}
      {selected?.mode !== 'agent' && <details className={styles.diagnostics}>
        <summary>Diagnóstico da descoberta <span>{diagnostics ? diagnostics.count : diagnosticsError ? 'indisponível' : '…'}</span></summary>
        {diagnosticsError ? <p className={styles.diagnosticHint}>Endpoint de diagnóstico indisponível: {diagnosticsError}</p>
          : !diagnostics ? <p className={styles.diagnosticHint}>Carregando sinais não classificados…</p>
          : diagnostics.items.length === 0 ? <p className={styles.diagnosticHint}>Nenhuma rota órfã ou padrão técnico encontrado.</p>
          : <ul className={styles.diagnosticList}>{diagnostics.items.map((item, index) => <li key={`${item.type}:${item.domain}:${item.raw_name}:${index}`}>
            <span>{diagnosticName(item.type)}</span><code title={item.raw_name}>{item.raw_name}</code><small>{item.domain} · {item.source} · {item.match_mode}</small>
          </li>)}</ul>}
      </details>}
    </>}
  </PageContainer>;
}
