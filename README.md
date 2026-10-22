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

Compile a interface:

```sh
(cd frontend && npm ci && npm run build)
```

Sirva `frontend/dist/` em `/sentinel/` com suporte a fallback SPA. Configure o proxy HTTPS para encaminhar `/sentinel-api/` ao backend `127.0.0.1:9000/`, removendo o prefixo `/sentinel-api/`. A interface já usa esse caminho em produção. Mantenha TLS ativo e não exponha a porta 9000 diretamente à Internet.

## Integrar telemetria do servidor

**Aplicações:** Sentinel tenta descobrir PM2, Docker, systemd e rotas Nginx. Execute Sentinel como usuário que consegue consultar os runtimes necessários. Associação manual em `apps.yml` é opcional e serve apenas para casos ambíguos.

**Nginx e tráfego HTTP:** inclua o formato de log em [deploy/nginx-sentinel.conf.example](deploy/nginx-sentinel.conf.example) no contexto `http {}` e use este access log nos blocos `server {}` relevantes:

```nginx
access_log /var/log/nginx/sentinel-access.log sentinel_json;
```

Valide e recarregue Nginx. Conceda ao usuário Sentinel somente leitura no arquivo e travessia dos diretórios. Se o caminho não for descoberto, defina `SENTINEL_NGINX_ACCESS_LOG` em `.env`. A coleta não guarda linhas HTTP completas.

**MySQL/MariaDB (opcional):** configure `SENTINEL_MYSQL_ENABLED`, host, usuário e senha em `.env`. Crie usuário de leitura com privilégios mínimos. Para ranking SQL, conceda `SELECT` apenas na tabela do Performance Schema indicada em [docs/mysql-monitoring.md](docs/mysql-monitoring.md). Sem acesso ao banco, os outros monitores continuam ativos.

## Monitorar outro servidor

Instale Sentinel Agent no servidor monitorado. Configure `SENTINEL_CENTRAL_URL` com URL HTTPS da Central e use o mesmo `SENTINEL_AGENT_TOKEN` em ambos, com pelo menos 32 caracteres aleatórios. O Agent envia snapshots por conexão de saída; não abre porta de entrada.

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

## Documentação técnica

- [Descoberta e cobertura de aplicações](docs/application-discovery.md)
- [Telemetria HTTP via Nginx](docs/requests-monitoring.md)
- [Monitoramento MySQL/MariaDB](docs/mysql-monitoring.md)
- [Interface web](frontend/README.md)
