# Sentinel 2.0

Monitor leve de hosts e aplicações com FastAPI, CQRS, React e SQLite local. O host local funciona sem `apps.yml`: Sentinel descobre PM2, serviços systemd, contêineres Docker e rotas Nginx. Nenhuma descoberta altera serviços, permissões ou configuração do servidor.

## Instalação local

Linux, como usuário sem privilégios administrativos:

```sh
cd backend
sh scripts/install.sh
.venv/bin/python -m app
```

O instalador cria `.venv` e, se necessário, `.env` com senha administrativa interativa e chave JWT aleatória. Não substitui `.env` existente. No Windows, instale `backend/requirements.txt` em um ambiente virtual, execute `python backend/scripts/bootstrap.py` e depois `python -m app` dentro de `backend`.

Revise `SENTINEL_ALLOWED_CLIENT_IPS`, `SENTINEL_ALLOWED_HOSTS`, `SENTINEL_TRUSTED_PROXY_IPS` e a porta antes do uso remoto. O padrão inicial do bootstrap permite apenas loopback. Todos os endpoints, inclusive `/health`, passam pela allowlist de IP e pelo TrustedHost. Os dados em `/api` exigem JWT, exceto a ingestão de agente, que exige token próprio. O deploy existente com PM2 e Nginx continua válido; `.env`, `apps.yml`, `.venv` e o SQLite são preservados na publicação.

## Descoberta e métricas

- **Host:** CPU, memória, disco e rede a cada 5 s.
- **Processos:** PM2, Docker e systemd a cada 15 s. Para evitar centenas de falsos aplicativos, unidades systemd só entram na lista quando combinam com rota Nginx ou associação manual. PM2 fornece PID, CPU/RAM via `psutil`, uptime e reinícios. Docker/systemd fornecem estado; CPU/RAM ficam `null` quando não há PID confiável.
- **Nginx:** configurações de `/etc/nginx`, inclusive `sites-enabled`, associam domínio, rota e porta ao processo. Requer log JSON Lines com `log_format sentinel_json` conforme [exemplo](deploy/nginx-sentinel.conf.example). Coleta incremental a cada 15 s, com checkpoints e agregados no SQLite.
- **MySQL:** resumo e conexões a cada 60 s; ranking de digests a cada 300 s, com consultas em segundo plano. Veja [guia MySQL](docs/mysql-monitoring.md).

Os intervalos e caminhos ficam em `backend/.env.example`. Fontes sem acesso aparecem como indisponíveis; `0` indica uma fonte acessível sem eventos. O SQLite `SENTINEL_STATE_DB_PATH` guarda ID estável do host, totais diários, último acesso, eventos de disponibilidade e checkpoints. Não guarda linhas de log ou corpos HTTP. Faça backup desse arquivo e dos arquivos `-wal`/`-shm` com a API parada ou pelo mecanismo de backup do SQLite.

`apps.yml` é opcional. Use [apps.example.yml](backend/apps.example.yml) somente para associações ambíguas, regras de exclusão ou caminhos de publicação. PM2 e Docker dependem de permissão do usuário para seus comandos. **Não** adicione o usuário Sentinel ao grupo Docker indiscriminadamente; ele equivale a acesso amplo ao host. Se Docker não estiver disponível, os demais coletores continuam.

Para o log, conceda apenas leitura ao usuário do Sentinel e travessia dos diretórios. Reaplique a ACL na rotação. Sentinel não requer root, não executa `chmod`, `nginx -T`, reload nem comandos de escrita. Se a configuração não apontar um `access_log ... sentinel_json`, configure `SENTINEL_NGINX_ACCESS_LOG` explicitamente. Arquivos descobertos são lidos separadamente; falha de qualquer fonte aparece como cobertura parcial.

## Central e Agent

Uma instalação local roda com `python -m app`. Para outro host, instale o mesmo backend e execute nele:

```sh
cd backend
.venv/bin/python -m app.agent
```

Configure no agente `SENTINEL_CENTRAL_URL=https://central.example.test` e `SENTINEL_AGENT_TOKEN` com ao menos 32 caracteres aleatórios. Configure o mesmo token na Central e permita o IP de saída do agente em `SENTINEL_ALLOWED_CLIENT_IPS`. A Central deve estar atrás de HTTPS com certificado confiável; o agente valida TLS com o trust store do sistema. O agente só faz conexões de saída e não abre porta. A Central grava o último snapshot por host no SQLite; `/api/hosts` sinaliza offline após 90 s sem recebimento, ou três vezes o intervalo de envio configurado, se maior. Relógios devem estar sincronizados em até 5 min. Para tráfego externo, limite também o acesso ao endpoint de ingestão no proxy.

O modo remoto entrega resumo de host, aplicações, MySQL e estado dos coletores. Histórico bruto de requests e ranking SQL permanecem no host de origem. O foco operacional é um host local; a lista de hosts remotos e seus snapshots já está disponível na API.

## Contratos HTTP

Todos os JSON abaixo são protegidos por JWT, salvo a ingestão do agente. Campos ausentes de telemetria são `null`; o estado da fonte explica a ausência.

| Recurso | Endpoint | Campos principais |
|---|---|---|
| Visão geral | `GET /api/overview` | `host`, contagem de aplicações por status, `requests_state`, `mysql_state` |
| Hosts | `GET /api/hosts` | `items[]`: `id`, `hostname`, `mode`, `status`, `sampled_at`, `last_seen_at` |
| Snapshot remoto | `GET /api/hosts/{id}/snapshot` | `system`, `applications`, `mysql`, `collectors`, `observed_at` |
| Aplicações | `GET /api/applications` | `items[]`: status, CPU/RAM, requisições, 7 dias, erros, latência, fontes, domínios e rotas |
| Aplicação | `GET /api/applications/{id}` | resumo, processos, endpoints recentes, eventos de disponibilidade |
| Popularidade | `GET /api/applications/ranking` | `most_used`, `least_used`, `telemetry_status`; ignora health e IPs internos |
| MySQL | `GET /api/database/overview`, `/timeseries`, `/processes`, `/query-digests` | snapshots compartilhados, sem consulta MySQL por request |
| Diagnósticos | `GET /api/diagnostics/collectors` | estados de host, processos, configuração/log Nginx, MySQL e provedores |
| Ingestão | `POST /api/agent/snapshots` | snapshot autenticado por Bearer token de agente; retorna 204 |

Os endpoints antigos de catálogos MySQL, tabelas, índices, atividade por tabela e Buffer Pool foram removidos. Rotas existentes de servidor, requests, autenticação e aplicações continuam. O ranking SQL separa comandos transacionais como `COMMIT`; `high_cost` usa a média por execução configurada.

## Interface e testes

```sh
cd backend && .venv/bin/python -B -m unittest discover -s tests -q
cd frontend && npm install && npm run typecheck && npm run build
```

Veja [monitoramento de requests](docs/requests-monitoring.md) para filtros e limitações da telemetria HTTP.
