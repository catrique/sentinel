# Sentinel 2.0

Monitor de servidor e aplicações. Descobre runtimes e rotas Nginx automaticamente. Não precisa de `apps.yml` para começar.

## Instalar no servidor

Requer Linux, Python 3.11+ e Node.js 20+ para compilar a interface. Execute Sentinel com usuário próprio, sem root.

```sh
git clone <url-do-repositorio> sentinel
cd sentinel
(cd backend && sh scripts/install.sh)
```

O instalador cria o ambiente Python e pede uma senha administrativa. Depois, revise `backend/.env`:

- `SENTINEL_ALLOWED_CLIENT_IPS`: IPs ou redes autorizados a acessar a API. O padrão permite apenas loopback.
- `SENTINEL_ALLOWED_HOSTS`: hostname usado no acesso.
- `SENTINEL_API_HOST=127.0.0.1` e `SENTINEL_API_PORT=9000`: mantenha a API local quando usar proxy HTTPS. Defina também `SENTINEL_TRUSTED_PROXY_IPS=127.0.0.1,::1` para o Sentinel validar o IP real enviado pelo proxy.
- `SENTINEL_NGINX_CONFIG_DIR=/etc/nginx`: diretório de descoberta Nginx.

Inicie a API:

```sh
(cd backend && .venv/bin/python -m app)
```

SQLite guarda dados fora do código em `~/.local/share/sentinel/state.sqlite3` por padrão. Defina `SENTINEL_DATA_DIR` ou `SENTINEL_STATE_DB_PATH` para outro volume. Em servidor Linux, `/var/lib/sentinel` é recomendado; crie o diretório e conceda acesso somente ao usuário do serviço. SQLite usa WAL, migrations e backup consistente diário (`state.backup.sqlite3`); configure `SENTINEL_STATE_BACKUP_PATH` e `SENTINEL_STATE_BACKUP_INTERVAL_SECONDS` se necessário. Retenção padrão: agregados diários por 365 dias e horários por 90 dias. Ajuste com `SENTINEL_STATE_RETENTION_DAYS` e `SENTINEL_STATE_HOURLY_RETENTION_DAYS`.

O workflow limpa a árvore `/opt/governo-digital/sentinel-api` antes da cópia. Ele preserva arquivos `*.sqlite3*` na raiz e interrompe a publicação antes da limpeza se os caminhos configurados para banco ou backup estiverem em outro local dessa árvore. Prefira guardar banco, WAL/SHM e backup fora da árvore publicada; confira os caminhos efetivos do processo no servidor antes de publicar.

O banco persiste agregados de host, MySQL, tráfego por aplicação e transições/incidentes de disponibilidade. Não persiste linhas HTTP, URLs, IPs de visitantes, SQL, digests ou acessos recentes. A janela detalhada de HTTP e o ranking SQL vivem somente em memória. Checkpoints guardam caminho técnico, inode e offset para retomar logs sem duplicar contadores.

Compile a interface:

```sh
(cd frontend && npm ci && npm run build)
```

Sirva `frontend/dist/` em `/sentinel/` com suporte a fallback SPA. Configure o proxy HTTPS para encaminhar `/sentinel-api/` ao backend `127.0.0.1:9000/`, removendo o prefixo `/sentinel-api/`. A interface já usa esse caminho em produção. Mantenha TLS ativo e não exponha a porta 9000 diretamente à Internet.

## Integrar telemetria do servidor

**Aplicações:** Sentinel tenta descobrir PM2, Docker, systemd e rotas Nginx. Execute Sentinel como usuário que consegue consultar os runtimes necessários. Associação manual em `apps.yml` é opcional e serve apenas para casos ambíguos.

**Nginx e tráfego HTTP:** Sentinel lê fontes `access_log` declaradas nos arquivos incluídos pela configuração ativa do Nginx. Suporta JSONL com os campos do exemplo e logs combined convencionais. O formato JSONL recomendado em [deploy/nginx-sentinel.conf.example](deploy/nginx-sentinel.conf.example) inclui host e latência, necessários para associar com segurança virtual hosts semelhantes e calcular tempos de resposta. Se optar por ele, inclua o formato no contexto `http {}` e use este access log nos blocos `server {}` relevantes:

```nginx
access_log /var/log/nginx/sentinel-access.log sentinel_json;
```

Valide e recarregue Nginx. Conceda ao usuário Sentinel somente leitura no arquivo e travessia dos diretórios. Se o caminho não for descoberto, defina `SENTINEL_NGINX_ACCESS_LOG` em `.env`. A coleta não guarda linhas HTTP completas.

Após cada logrotate, confira manualmente se o novo `sentinel-access.log` ainda pode ser lido pelo usuário do serviço e se o arquivo rotacionado permaneceu acessível tempo suficiente para a leitura incremental. Use os diagnósticos autenticados para verificar estado da fonte, eventos aceitos/rejeitados e cobertura; não exponha linhas brutas nem altere permissões sem uma janela operacional autorizada.

O ranking de utilização distingue alcance estimado, requisições relevantes e dias ativos. O alcance por endereço de cliente fica indisponível até o operador validar a origem de `$remote_addr` e definir `SENTINEL_REACH_CLIENT_IP_VERIFIED=true`; veja [docs/requests-monitoring.md](docs/requests-monitoring.md). Essa opção não altera Nginx. Endereço distinto não equivale a pessoa distinta.

**MySQL/MariaDB (opcional):** configure `SENTINEL_MYSQL_ENABLED`, host, usuário e senha em `.env`. Crie usuário de leitura com privilégios mínimos. Para ranking SQL, conceda `SELECT` apenas na tabela do Performance Schema indicada em [docs/mysql-monitoring.md](docs/mysql-monitoring.md). Sem acesso ao banco, os outros monitores continuam ativos.

## Monitorar outro servidor

Instale Sentinel Agent no servidor monitorado. Configure `SENTINEL_CENTRAL_URL` com URL HTTPS da Central e `SENTINEL_AGENT_TOKEN` com uma credencial aleatória exclusiva de pelo menos 32 caracteres. Obtenha o `host_id` estável do agente pelo endpoint local autenticado `/api/hosts` e configure na Central `SENTINEL_AGENT_TOKENS` como JSON, por exemplo `{"host-id-do-agente":"credencial-exclusiva"}`. A Central vincula cada credencial ao `host_id` declarado; credenciais compartilhadas não são aceitas. O Agent envia snapshots por conexão de saída; não abre porta de entrada.

```sh
(cd backend && .venv/bin/python -m app.agent)
```

Permita na Central somente o IP do Agent em `SENTINEL_ALLOWED_CLIENT_IPS`. Veja detalhes de segurança e campos em [backend/.env.example](backend/.env.example).

## Verificar instalação

Abra `/sentinel/`, autentique e confira aplicações e coletas. Diagnósticos disponíveis em `GET /api/diagnostics/collectors`; a API exige JWT e respeita a allowlist de IP. Se uma integração estiver sem permissão ou configuração, Sentinel mostra a causa e preserva as demais coletas.

Execute testes e validações antes de publicar:

```sh
(cd backend && .venv/bin/python -m unittest discover -s tests -q)
(cd frontend && npm ci && npm run typecheck && npm test && npm run build)
```

Após primeiro login, Sentinel abre Visão Gerencial. Use Visão Técnica para diagnóstico e investigação. Histórico gerencial do host local vem dos agregados SQLite. Agentes remotos enviam snapshot atual; histórico remoto ainda não é persistido pela Central.

Verificações manuais após deploy ou logrotate, executadas no servidor por operador autorizado. Defina `SENTINEL_USER` e `SENTINEL_STATE_DB_PATH` com os valores efetivos do serviço antes de executar:

```sh
sudo -u "$SENTINEL_USER" test -r /var/log/nginx/sentinel-access.log
namei -l /var/log/nginx/sentinel-access.log
sqlite3 -readonly "$SENTINEL_STATE_DB_PATH" 'PRAGMA integrity_check;'
```

Confirme também no endpoint autenticado de diagnósticos que a fonte Nginx está legível, que os checkpoints avançam e que os indicadores não retrocedem após rotação ou deploy. Verifique a configuração de logrotate para manter a leitura do arquivo novo e do rotacionado. Esses comandos não reiniciam serviços nem alteram permissões.

## Documentação técnica

- [Descoberta e cobertura de aplicações](docs/application-discovery.md)
- [Telemetria HTTP via Nginx](docs/requests-monitoring.md)
- [Monitoramento MySQL/MariaDB](docs/mysql-monitoring.md)
- [Persistência, retenção e privacidade](docs/state-storage.md)
- [Interface web](frontend/README.md)
