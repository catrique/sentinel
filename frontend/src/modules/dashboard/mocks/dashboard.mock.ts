import type { DashboardSnapshot } from '../models/dashboard.model';

// Apenas painéis ainda sem coletores reais permanecem nesta fonte demonstrativa.
export const dashboardMock: DashboardSnapshot = {
  summaries: [
    {
      title: 'Banco de dados',
      path: '/database',
      value: '42',
      unit: 'queries/s',
      description: 'MySQL · instância principal',
      rows: [
        { label: 'Conexões ativas', value: '18 / 151', tone: 'neutral' },
        { label: 'Disponibilidade', value: 'Online', tone: 'success' },
      ],
    },
    {
      title: 'Segurança',
      path: '/security',
      value: '17',
      unit: 'eventos suspeitos',
      description: 'Atividade no perímetro da operação',
      rows: [
        { label: 'IPs bloqueados', value: '6', tone: 'warning' },
        { label: 'Tentativas SSH', value: '12', tone: 'neutral' },
      ],
    },
  ],
};
