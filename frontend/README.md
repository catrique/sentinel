# Sentinel frontend

React, TypeScript, Vite, RxJS e CSS Modules. Quatro áreas autenticadas: Visão Geral, Aplicações, MySQL e Servidor. Login, logout, Bearer JWT e tratamento central de 401/403 continuam no cliente HTTP compartilhado.

## Executar e validar

```sh
npm ci
npm run dev
npm run typecheck
npm test
npm run build
```

O backend deve estar acessível em `127.0.0.1:9000` para login local. Produção usa `/sentinel/` e `/sentinel-api/api`; o proxy Vite encaminha a API durante desenvolvimento.

## Telas e contratos

- **Visão Geral:** métricas atuais do host, status MySQL, contagem e tráfego das aplicações, saúde dos coletores (`GET /api/diagnostics/collectors`).
- **Aplicações:** descoberta automática (`GET /api/applications`), busca, filtro de status e ordenação por popularidade dos últimos sete dias ou tráfego de hoje. Detalhes mostram somente telemetria disponível, histórico diário, disponibilidade, latência e erros.
- **MySQL:** resumo e séries reais (`/api/database/overview`, `/timeseries`) e Top 10 do Performance Schema. Ranking atualiza a cada cinco minutos; resumo a cada minuto.
- **Servidor:** recursos do host, armazenamento, rede e processos. Informações avançadas ficam recolhidas.

Quando há mais de um host, o seletor consulta `/api/hosts`; hosts remotos usam `/api/hosts/{id}/snapshot`. O contrato atual do agente envia resumo de CPU/RAM, aplicações e MySQL. Detalhes de rede, armazenamento, processos e ranking SQL remoto não estão nesse snapshot e são indicados como indisponíveis.

Polling compartilha snapshots RxJS e cancela subscriptions sem consumidores. Aplicações consultam a cada 5 s, host a cada 5 s, processos a cada 15 s, resumo MySQL a cada 60 s e ranking a cada 300 s. Erros de atualização preservam a última amostra válida e aparecem como estado de erro; ausência de telemetria permanece diferente de zero.

## Estrutura

`src/modules/` organiza autenticação, aplicações, dashboard, MySQL e host. `src/core/hosts/` guarda seleção de host e diagnóstico de coletores. `src/shared/networking/` centraliza HTTP e queries; `src/shared/components/` mantém componentes e CSS Modules reutilizáveis.
