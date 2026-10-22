import { Cpu, Database, LayoutDashboard, Server } from 'lucide-react';

export const navigationGroups = [
  {
    label: 'Monitoramento',
    items: [
      { path: '/', label: 'Visão Geral', icon: LayoutDashboard },
      { path: '/applications', label: 'Aplicações', icon: Server },
      { path: '/database', label: 'MySQL', icon: Database },
      { path: '/server', label: 'Servidor', icon: Cpu },
    ],
  },
];

export function pageTitle(pathname: string): string {
  if (pathname.startsWith('/applications/')) return 'Detalhe do sistema';
  return (
    navigationGroups
      .flatMap((group) => group.items)
      .find((item) => item.path === pathname)?.label ?? 'Visão Geral'
  );
}
