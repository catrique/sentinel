import {
  Activity,
  Cpu,
  Database,
  LayoutDashboard,
  Server,
  Settings2,
  ShieldCheck,
} from 'lucide-react';

export const navigationGroups = [
  {
    label: 'Monitoramento',
    items: [
      { path: '/', label: 'Dashboard', icon: LayoutDashboard },
      { path: '/applications', label: 'Sistemas', icon: Server },
      { path: '/requests', label: 'Requisições', icon: Activity },
      { path: '/database', label: 'Banco de dados', icon: Database },
      { path: '/server', label: 'Servidor', icon: Cpu },
    ],
  },
  {
    label: 'Segurança',
    items: [{ path: '/security', label: 'Segurança', icon: ShieldCheck }],
  },
  {
    label: 'Configuração',
    items: [{ path: '/settings', label: 'Configurações', icon: Settings2 }],
  },
];

export function pageTitle(pathname: string): string {
  if (pathname.startsWith('/applications/')) return 'Detalhe do sistema';
  return (
    navigationGroups
      .flatMap((group) => group.items)
      .find((item) => item.path === pathname)?.label ?? 'Dashboard'
  );
}
