import type { DashboardSnapshot } from '../models/dashboard.model';

// Apenas painéis ainda sem coletores reais permanecem nesta fonte demonstrativa.
export const dashboardMock: DashboardSnapshot = {
  summaries: [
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
