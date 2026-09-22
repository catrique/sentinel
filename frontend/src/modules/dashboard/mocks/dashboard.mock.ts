import type { DashboardSnapshot } from '../models/dashboard.model';

// Apenas painéis ainda sem coletores reais permanecem nesta fonte demonstrativa.
export const dashboardMock: DashboardSnapshot = {
  summaries: [
    {
      title: 'Aplicações',
      path: '/applications',
      value: '9',
      unit: 'sistemas',
      description: 'Disponibilidade da operação',
      rows: [
        { label: 'Online', value: '8', tone: 'success' },
        { label: 'Degradado', value: '1', tone: 'warning' },
        { label: 'Offline', value: '0', tone: 'neutral' },
      ],
    },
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
