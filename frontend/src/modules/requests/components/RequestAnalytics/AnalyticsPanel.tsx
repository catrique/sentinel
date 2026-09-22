import { useId, type ReactNode } from 'react';
import { EmptyState } from '../../../../shared/components/EmptyState/EmptyState';
import { LoadingState } from '../../../../shared/components/LoadingState/LoadingState';
import { formatDateTime } from '../../../../shared/formatters/format-date-time';
import { formatNumber } from '../../../../shared/utils/format';
import { ANALYTICS_RECORD_LIMIT } from '../../models/request-analytics.model';
import type { RequestCollectionMetadata } from '../../models/request-collection.model';
import styles from './RequestAnalytics.module.css';

const presentation = {
  endpoints: { title: 'Endpoints', unit: 'endpoints', description: 'Estatísticas por sistema, método e endpoint normalizado',
    empty: 'Nenhum endpoint registrado na janela disponível.', filtered: 'Nenhum endpoint corresponde aos filtros selecionados.' },
  errors: { title: 'Top erros', unit: 'registros', description: 'Ocorrências 4xx e 5xx por sistema, método, endpoint e status',
    empty: 'Nenhum erro registrado na janela disponível.', filtered: 'Nenhum erro corresponde aos filtros selecionados.' },
};

interface AnalyticsPanelProps {
  kind: keyof typeof presentation;
  metadata: RequestCollectionMetadata | null;
  total: number;
  filteredTotal: number;
  filters: ReactNode;
  pagination: ReactNode;
  children: ReactNode;
}

export function AnalyticsPanel({ kind, metadata, total, filteredTotal, filters, pagination, children }: AnalyticsPanelProps) {
  const titleId = useId();
  const text = presentation[kind];
  const active = metadata?.telemetry_status === 'active';
  return (
    <section className={styles.panel} aria-labelledby={titleId}>
      <header className={styles.header}><h2 id={titleId}>{text.title}</h2><p>{text.description}</p></header>
      {filters}
      {active && <div className={styles.summary}>
        <strong role='status'>{formatNumber(filteredTotal)} de {formatNumber(total)} {text.unit} carregados</strong>
        <span>Busca e ordenação nesta lista · até {ANALYTICS_RECORD_LIMIT} {text.unit}</span>
        {metadata.coverage_start && <span title={`${formatDateTime(metadata.coverage_start)} → ${formatDateTime(metadata.coverage_end ?? metadata.coverage_start)}`}>
          {formatNumber(metadata.events_loaded)} eventos na janela disponível
        </span>}
        {metadata.truncated && <span className={styles.partial}>Cobertura parcial</span>}
        {total >= ANALYTICS_RECORD_LIMIT && <span className={styles.partial}>Limite da lista atingido</span>}
      </div>}
      {!metadata ? <LoadingState message={`Carregando ${text.title.toLocaleLowerCase('pt-BR')}...`} />
        : !active ? <EmptyState title='Telemetria HTTP indisponível.' description={metadata.availability.message} />
          : total === 0 ? <EmptyState title={text.empty} description='A atualização automática permanece ativa.' />
            : filteredTotal === 0 ? <EmptyState title={text.filtered} description='Ajuste a busca ou limpe os filtros para explorar a lista carregada.' />
              : children}
      {active && pagination}
    </section>
  );
}
