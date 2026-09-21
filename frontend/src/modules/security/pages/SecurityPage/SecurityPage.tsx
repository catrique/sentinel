import { ShieldCheck } from 'lucide-react';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { SecurityTable } from '../../components/SecurityTable/SecurityTable';
import { TopTargets } from '../../components/TopTargets/TopTargets';
import { securityMock } from '../../mocks/security.mock';
import styles from './SecurityPage.module.css';

export function SecurityPage() {
  return (
    <PageContainer
      title='Segurança'
      description='Sinais de risco e atividade suspeita em um único lugar.'
    >
      <MetricGrid metrics={securityMock.metrics} />
      <Panel
        title='Origens suspeitas'
        description='Classificação e bloqueios simulados. Nenhuma regra real é aplicada.'
      >
        <SecurityTable sources={securityMock.sources} />
      </Panel>
      <div className={styles.bottom}>
        <Panel title='Top alvos' description='Rotas mais procuradas na amostra'>
          <TopTargets targets={securityMock.targets} />
        </Panel>
        <section className={styles.note}>
          <ShieldCheck size={30} aria-hidden='true' />
          <h2>Visibilidade antes da ação.</h2>
          <p>
            Esta é uma prévia da área de segurança. Eventos, pontuações e
            bloqueios são dados demonstrativos.
          </p>
          <div>
            <span>Coleta de eventos</span>
            <strong>Não conectada</strong>
          </div>
          <div>
            <span>Bloqueio de endereços</span>
            <strong>Não habilitado</strong>
          </div>
        </section>
      </div>
    </PageContainer>
  );
}
