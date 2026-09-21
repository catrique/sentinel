import { applicationsMock } from '../../applications/mocks/applications.mock';
import { formatNumber } from '../../../shared/utils/format';
import type { DashboardSnapshot } from '../models/dashboard.model';

const totalRequests = applicationsMock.reduce(
  (sum, app) => sum + app.requestsToday,
  0,
);

// Somente métricas demonstrativas. O status real da API fica na sessão.
export const dashboardMock: DashboardSnapshot = {
  resources: [
    {
      label: 'CPU',
      value: '21',
      unit: '%',
      description: '8 vCPUs · carga estável',
      progress: 21,
      tone: 'info',
    },
    {
      label: 'Memória RAM',
      value: '47',
      unit: '%',
      description: '7,5 GB de 16 GB',
      progress: 47,
      tone: 'success',
    },
    {
      label: 'Armazenamento',
      value: '38',
      unit: '%',
      description: '76 GB de 200 GB',
      progress: 38,
      tone: 'info',
    },
    {
      label: 'Uptime',
      value: '18d',
      unit: '4h',
      description: 'Desde 03 set · 08:32',
      tone: 'success',
    },
  ],
  traffic: [
    12, 10, 14, 11, 9, 8, 12, 20, 34, 42, 35, 46, 40, 34, 48, 62, 46, 56, 44,
    51, 38, 42, 28, 32, 24,
  ].map((value, index) => ({
    label: `${String(index).padStart(2, '0')}:00`,
    value,
  })),
  trafficTotal: formatNumber(totalRequests),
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
      title: 'Requisições',
      path: '/requests',
      value: formatNumber(totalRequests),
      unit: 'hoje',
      description: 'Tráfego consolidado dos sistemas',
      rows: [
        { label: 'Latência P95', value: '184 ms', tone: 'info' },
        { label: 'Taxa de erros', value: '0,38%', tone: 'neutral' },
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
