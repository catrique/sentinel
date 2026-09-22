import { Database } from 'lucide-react';
import { MetricGrid } from '../../../../shared/components/MetricGrid/MetricGrid';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { Panel } from '../../../../shared/components/Panel/Panel';
import { StatusBadge } from '../../../../shared/components/StatusBadge/StatusBadge';
import { TimeSeriesChart } from '../../../../shared/components/TimeSeriesChart/TimeSeriesChart';
import { SlowQueryTable } from '../../components/SlowQueryTable/SlowQueryTable';
import { databaseMock } from '../../mocks/database.mock';
import styles from './DatabasePage.module.css';

export function DatabasePage() {
  return (
    <PageContainer
      title='Banco de dados'
      description='Capacidade, desempenho e atividade da camada de dados.'
    >
      <div className={styles.instance}>
        <span className={styles.icon}>
          <Database size={21} aria-hidden='true' />
        </span>
        <div>
          <h2>{databaseMock.engine}</h2>
          <p>{databaseMock.version}</p>
        </div>
        <StatusBadge tone='success'>Online · prévia</StatusBadge>
      </div>
      <MetricGrid metrics={databaseMock.metrics} />
      <Panel
        title='Atividade do banco'
        description='Volume demonstrativo de comandos por segundo'
      >
        <TimeSeriesChart
          points={databaseMock.throughput}
          label='Queries por segundo'
          unit='queries/s'
        />
      </Panel>
      <Panel
        title='Queries lentas'
        description='Amostra de operações acima de 1 segundo. O conteúdo SQL não é exibido.'
      >
        <SlowQueryTable queries={databaseMock.slowQueries} />
      </Panel>
    </PageContainer>
  );
}
