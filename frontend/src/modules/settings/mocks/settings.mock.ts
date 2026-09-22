import { environment } from '../../../environments/environment';
import { platformMock } from '../../../environments/platform.mock';
import type { SettingsGroup } from '../models/settings.model';

export const settingsMock: SettingsGroup[] = [
  {
    title: 'Servidor',
    description:
      'Identidade demonstrativa do nó. A URL da API utiliza a configuração atual do frontend.',
    items: [
      { label: 'Nome do nó', value: platformMock.nodeName },
      { label: 'Ambiente', value: `${platformMock.environment} (prévia)` },
      { label: 'API', value: environment.apiBaseUrl },
    ],
  },
  {
    title: 'Segurança',
    description:
      'Estrutura futura de controle de acesso. Nenhuma política é aplicada por esta tela.',
    items: [
      { label: 'IPs permitidos', value: 'Não informado nesta prévia' },
      { label: 'Origins permitidas', value: 'Não informado nesta prévia' },
      { label: 'Hosts permitidos', value: 'Não informado nesta prévia' },
    ],
  },
  {
    title: 'Coletores',
    description: 'Integrações previstas para as próximas etapas do Sentinel.',
    items: [
      { label: 'Sistema', value: 'Não conectado' },
      { label: 'Nginx', value: 'Não conectado' },
      { label: 'Banco', value: 'Não conectado' },
      { label: 'Fail2Ban', value: 'Não conectado' },
    ],
  },
];
