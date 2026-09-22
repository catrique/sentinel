import { Activity } from 'lucide-react';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatNumber } from '../../../../shared/utils/format';
import type { useFilteredRequests } from '../../hooks/use-filtered-requests';
import { RECENT_REQUEST_LIMIT } from '../../models/request-explorer.model';
import type { RecentRequests } from '../../queries/get-recent-requests/get-recent-requests.model';
import { RequestFilters } from '../RequestFilters/RequestFilters';
import { RequestPagination } from '../RequestPagination/RequestPagination';
import { RequestTable } from '../RequestTable/RequestTable';
import styles from './RequestExplorer.module.css';

interface RequestExplorerProps {
  recent: RecentRequests | null;
  error: string | null;
  explorer: ReturnType<typeof useFilteredRequests>;
}

export function RequestExplorer({ recent, error, explorer }: RequestExplorerProps) {
  const unavailable = recent ? recent.telemetry_status !== 'active' : Boolean(error);
  const limited = recent && (recent.truncated || recent.events_loaded > explorer.total);
  const clearAction = <button type='button' className={styles.clear} onClick={explorer.resetFilters}>Limpar filtros</button>;

  return (
    <section className={styles.explorer} aria-labelledby='request-explorer-title'>
      <header className={styles.header}>
        <div>
          <h2 id='request-explorer-title'>Requisições</h2>
          <p>Investigue os acessos recentes combinando filtros e ordenação.</p>
        </div>
        <span className={styles.live}><Activity size={14} aria-hidden='true' /> Atualização automática · 5 s</span>
      </header>
      <RequestFilters value={explorer.filters} onChange={explorer.updateFilters}
        onReset={explorer.resetFilters} onRemove={explorer.removeFilter}
        activeFilters={explorer.activeFilters} {...explorer.options} />
      {recent && !unavailable && (
        <div className={styles.summary}>
          <strong role='status'>{explorer.activeFilters.length > 0
            ? formatNumber(explorer.filteredTotal) + ' de ' + formatNumber(explorer.total)
            : formatNumber(explorer.total)} requisições carregadas</strong>
          <span>Busca e filtros nesta lista · até {RECENT_REQUEST_LIMIT} acessos recentes</span>
          <div className={styles.coverage}>
            {recent.coverage_start && <span>Janela disponível em memória: {formatDateTime(recent.coverage_start)} → {formatDateTime(recent.coverage_end ?? recent.coverage_start)}</span>}
            <span>{formatNumber(recent.events_loaded)} eventos em memória</span>
            {limited && <span className={styles.partial}>Amostra parcial do tráfego</span>}
          </div>
        </div>
      )}
      {error && recent && !unavailable && <p className={styles.warning} role='status'>Não foi possível atualizar a lista. Os últimos dados recebidos foram preservados. {error}</p>}
      {unavailable ? (
        <EmptyState title='Telemetria HTTP indisponível' description={error ?? recent?.availability.message ?? 'Aguarde o restabelecimento da coleta HTTP.'} />
      ) : !recent ? (
        <LoadingState message='Carregando requisições recentes...' />
      ) : explorer.total === 0 ? (
        <EmptyState title='Nenhuma requisição registrada na janela disponível.' description='A lista será atualizada automaticamente quando novos eventos chegarem.' />
      ) : explorer.filteredTotal === 0 ? (
        <EmptyState title='Nenhuma requisição corresponde aos filtros selecionados.' description='Ajuste a busca ou remova filtros para explorar os acessos carregados.' action={clearAction} />
      ) : (
        <RequestTable records={explorer.records} sort={explorer.sort} onSort={explorer.changeSort} page={explorer.currentPage} />
      )}
      {recent && !unavailable && <RequestPagination page={explorer.currentPage} pageCount={explorer.pageCount}
        pageSize={explorer.pageSize} total={explorer.filteredTotal} onPageChange={explorer.changePage}
        onPageSizeChange={explorer.changePageSize} />}
    </section>
  );
}
