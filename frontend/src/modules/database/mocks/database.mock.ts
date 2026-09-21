import type { DatabaseSnapshot } from '../models/database.model';

export const databaseMock: DatabaseSnapshot = {
  engine: 'MySQL',
  version: '8.0 · instância demonstrativa',
  metrics: [
    {
      label: 'Conexões',
      value: '18',
      unit: '/ 151',
      description: '12% da capacidade',
      progress: 12,
      tone: 'success',
    },
    { label: 'Queries/s', value: '42', description: 'Média no período' },
    {
      label: 'Queries hoje',
      value: '482.193',
      description: 'Comandos executados',
    },
    {
      label: 'Threads running',
      value: '3',
      description: 'Threads em execução',
    },
    {
      label: 'Slow queries',
      value: '27',
      description: 'Duração acima de 1s',
      tone: 'warning',
    },
    {
      label: 'Locks',
      value: '0',
      description: 'Sem contenção na amostra',
      tone: 'success',
    },
  ],
  throughput: [18, 16, 15, 20, 28, 34, 42, 38, 46, 52, 42, 36, 42].map(
    (value, index) => ({
      label: `${String(index * 2).padStart(2, '0')}:00`,
      value,
    }),
  ),
  slowQueries: [
    {
      id: 'query-1',
      application: 'API Integração',
      duration: 2480,
      type: 'SELECT',
      executedAt: '14:28:16',
    },
    {
      id: 'query-2',
      application: 'Protocolos Educação',
      duration: 1842,
      type: 'SELECT',
      executedAt: '14:22:43',
    },
    {
      id: 'query-3',
      application: 'Serviços Digitais',
      duration: 1264,
      type: 'UPDATE',
      executedAt: '14:18:05',
    },
    {
      id: 'query-4',
      application: 'API Integração',
      duration: 1120,
      type: 'SELECT',
      executedAt: '14:12:32',
    },
  ],
};
