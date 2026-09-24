# Sentinel

Plataforma privada Sentinel, com API FastAPI autenticada por JWT e interface React + TypeScript. Os coletores reais observam recursos/processos do servidor e requisições HTTP a partir do log estruturado do Nginx; ainda não há histórico persistente, banco de dados ou alterações automáticas de infraestrutura.

## Backend no Windows Git Bash

```bash
cd backend
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
cp apps.example.yml apps.yml
python scripts/create_password_hash.py
```

Copie o hash Argon2 exibido pelo script para `SENTINEL_PASSWORD_HASH` no `.env`. Gere também uma chave aleatória forte, por exemplo:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Copie o resultado para `SENTINEL_SECRET_KEY`. O backend interrompe a inicialização com um erro de configuração se o hash ou a chave estiverem ausentes. Em seguida, execute:

```bash
python -m app
```

A API estará em `http://127.0.0.1:9000`. A allowlist protege também `/health`; a porta do backend não possui endpoints HTTP públicos.

Para desenvolvimento com reload, use `uvicorn app.main:app --reload --host 127.0.0.1 --port 9000 --no-proxy-headers --no-access-log`.

## Segurança de acesso à API

Adicione ao `.env` real as configurações do exemplo, adaptando hosts e origens ao ambiente:

```dotenv
SENTINEL_ALLOWED_CLIENT_IPS=10.1.13.19
SENTINEL_TRUSTED_PROXY_IPS=127.0.0.1,::1
SENTINEL_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
SENTINEL_ALLOWED_HOSTS=localhost,127.0.0.1
SENTINEL_SYSTEM_DISK_PATH=
```

As listas são separadas por vírgula. Clientes e proxies aceitam IPs individuais IPv4/IPv6 e redes CIDR, por exemplo `10.1.13.19,10.1.13.20,10.1.14.0/24`. CIDRs com bits de host preenchidos são rejeitados para não ampliar acesso por engano. Sem configuração de clientes, toda a API fica bloqueada; sem hosts configurados, o TrustedHost rejeita as requisições, inclusive `/health`.

`SENTINEL_SYSTEM_DISK_PATH` seleciona o filesystem exibido nas métricas. Quando vazio, o Sentinel usa automaticamente a raiz do filesystem no Linux e o drive da aplicação no Windows.

## Monitoramento de requisições do Nginx

O Sentinel consome exclusivamente um arquivo JSON Lines gerado por um `log_format` estruturado. Ele não tenta interpretar formatos arbitrários de `access.log`. O exemplo completo está em [`deploy/nginx-sentinel.conf.example`](deploy/nginx-sentinel.conf.example) e deve ser adaptado e aplicado manualmente pelo administrador do servidor.

O IP apresentado é exclusivamente o `$remote_addr` entregue pelo Nginx no evento. O Sentinel valida IPv4 e IPv6; valores ausentes ou inválidos aparecem como indisponíveis sem descartar o restante do acesso. Ele não reconstrói cadeias `X-Forwarded-For` e não altera `real_ip` ou proxies confiáveis: essa definição permanece sob responsabilidade da configuração do Nginx. O formato usa `$uri`, portanto query strings não entram na telemetria.

Configure no `.env` do backend:

```dotenv
SENTINEL_NGINX_ENABLED=true
SENTINEL_NGINX_ACCESS_LOG=/var/log/nginx/sentinel-access.log
SENTINEL_NGINX_MAX_EVENTS=200000
```

O usuário que executa o Sentinel precisa de permissão **somente de leitura** no arquivo configurado. Conceda essa permissão por grupo ou ACL de acordo com a política do servidor; não use `chmod 777`. O Sentinel não altera permissões, não executa `chmod`/`chown`, não modifica `/etc/nginx` e não recarrega o Nginx.

Quando a coleta está desabilitada, não configurada, o arquivo não existe ou não pode ser lido, a API continua operando e retorna estado, existência, legibilidade, cobertura e última ingestão sem revelar o caminho. Ausência da fonte produz métricas HTTP `null`, nunca zeros sintéticos. Um arquivo legível e vazio representa coleta ativa com zero requests. O cache incremental mantém no máximo `SENTINEL_NGINX_MAX_EVENTS`, detecta append, truncamento e rotação e informa quando a cobertura é parcial.

O fluxo é **allowlist de IP → TrustedHost → CORS → JWT → Query/Command**. No Uvicorn 0.53 usado pelo projeto, `--root-path /sentinel-api` faz o `scope["path"]` recebido pelo middleware começar com `/sentinel-api`, embora o roteador ainda encontre `/api/...`. Por isso, a restrição cobre todo request HTTP do backend e não depende de path ou `root_path`, inclusive login, health check, preflight e rotas futuras. Um IP bloqueado recebe `403` com `{"detail":"Acesso não autorizado."}` antes da leitura de credenciais.

Headers `X-Forwarded-For` e `X-Real-IP` só são considerados quando o IP da conexão pertence à lista de proxies confiáveis. A cadeia `X-Forwarded-For` é percorrida da direita para a esquerda, até o primeiro IP não confiável, evitando aceitar um IP forjado à esquerda. `X-Real-IP` é usado apenas quando `X-Forwarded-For` não existe. Endereços inválidos no trecho confiável bloqueiam a requisição. Os proxies confiáveis devem acrescentar o IP real da conexão ao `X-Forwarded-For` ou sobrescrever `X-Real-IP`; nunca repassar esses valores cegamente.

Para validar no servidor sem usar um token real nos comandos abaixo, substitua `SEU_HOST` por um host presente em `SENTINEL_ALLOWED_HOSTS`:

```bash
# Simula cliente externo chegando pelo proxy confiável: esperado HTTP 403
curl -i http://127.0.0.1:9000/api/status \
  -H 'Host: SEU_HOST' \
  -H 'X-Forwarded-For: 179.84.134.86'

# IP autorizado, sem JWT: esperado HTTP 401
curl -i http://127.0.0.1:9000/api/status \
  -H 'Host: SEU_HOST' \
  -H 'X-Forwarded-For: 10.1.13.19'
```

Depois, confirme pelo navegador: rede autorizada e credenciais corretas devem acessar os endpoints com `200`; em 4G/5G, as mesmas credenciais devem receber `403`. Para testar JWT por linha de comando, use apenas um placeholder local como `Authorization: Bearer <TOKEN_DE_TESTE>` e descarte o token ao final; não registre nem publique seu valor.

**Inicialização:** `python -m app` usa host/porta do `.env` e desativa a reescrita de IP pelo Uvicorn. Se a instalação existente iniciar Uvicorn diretamente, seus argumentos devem incluir `--no-proxy-headers`, inclusive sob PM2. Isso preserva o peer TCP para a validação de confiança feita pelo Sentinel. O entrypoint também desativa access logs, que incluem query strings potencialmente sensíveis; no comando direto, use `--no-access-log`. Requests bloqueados geram somente um log discreto com IP resolvido, método e path, sem headers, query string ou corpo. O comando de criação do processo PM2 não está versionado neste repositório; a configuração existente no servidor deve ser conferida manualmente. Veja a [documentação do Uvicorn sobre proxy headers](https://www.uvicorn.org/settings/#http).

## Monitoramento de processos das aplicações

O PM2 fornece nome, PID, status, `pm_uptime` e `pm2_env.restart_time` em um snapshot compartilhado com cache curto. CPU e RSS não usam `monit`: um sampler central consulta os PIDs com `psutil` a cada dois segundos. A primeira chamada de CPU apenas prepara o contador e retorna `null`; a leitura seguinte passa a ser válida. Trocas de PID reiniciam esse processo, e falhas de acesso ou processos encerrados aparecem como indisponíveis em vez de zero.

Applications correlaciona esses snapshots com o repositório incremental de Requests usando as regras `request_matching` do `apps.yml`. Contagens, latência, erros e último acesso só são preenchidos quando a fonte HTTP está ativa.

## Ativação manual do log Nginx

Para excluir paths da análise sem alterar o log bruto e explorar Endpoints/Top
erros com filtros, ordenação e paginação, consulte [Monitoramento de Requests](docs/requests-monitoring.md).

O snippet minimalista está em [`deploy/nginx-sentinel.conf.example`](deploy/nginx-sentinel.conf.example). O `log_format sentinel_json` deve ficar no contexto `http`; o `access_log` deve ficar no `server` que atende `/sentinel/` e `/sentinel-api/`. Ele usa `$uri`, sem query string, e não registra Authorization, cookies, corpo, referer ou user-agent.

Depois de adaptar o hostname e os caminhos, um administrador deve executar manualmente:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo test -f /var/log/nginx/sentinel-access.log
sudo tail -n 1 /var/log/nginx/sentinel-access.log
```

Conceda ao usuário real do processo Sentinel somente leitura no arquivo, por exemplo com uma ACL específica (substitua `sentinel`):

```bash
pm2 pid sentinel-api
ps -o user= -p "$(pm2 pid sentinel-api)"
sudo setfacl -m u:sentinel:r-- /var/log/nginx/sentinel-access.log
sudo -u sentinel test -r /var/log/nginx/sentinel-access.log
```

Use exatamente o usuário mostrado pelo segundo comando. Se o arquivo estiver legível, mas o teste ainda falhar, confira também a permissão de travessia dos diretórios com `namei -l /var/log/nginx/sentinel-access.log`.

A rotação do log cria um arquivo novo e, portanto, deve reaplicar a ACL. Adicione ao bloco do Nginx em `/etc/logrotate.d/nginx`, adaptando o usuário, sem criar um segundo bloco para o mesmo arquivo:

```text
postrotate
    /usr/bin/setfacl -m u:sentinel:r-- /var/log/nginx/sentinel-access.log 2>/dev/null || true
    [ ! -s /run/nginx.pid ] || kill -USR1 `cat /run/nginx.pid`
endscript
```

Preserve as demais diretivas e o `postrotate` já existente da distribuição; incorpore somente o `setfacl` a ele. O Sentinel não escreve nesse log, não altera Nginx, permissões ou sudoers e não executa reload.

Em produção, configure `SENTINEL_ALLOWED_HOSTS` com o hostname/IP usado para acessar o Sentinel (sem esquema ou porta) e mantenha `127.0.0.1`/`localhost` se usados pelo health check local. Configure `SENTINEL_ALLOWED_ORIGINS` com origens completas, sem caminho ou barra final. Não há wildcard: CORS permite apenas `GET`, `POST`, `Authorization` e `Content-Type`, além dos headers simples do protocolo. Para desenvolvimento local, autorize explicitamente o IP observado pela API; o proxy atual do Vite conecta por loopback, que não está na allowlist de clientes do exemplo. Não amplie a allowlist de produção para resolver uma configuração local.

O frontend continua público e chama `/sentinel-api/api` na mesma origem. No login, `401` mostra “Usuário ou senha inválidos.” e `403` mostra “Acesso não autorizado para este dispositivo.”. Um `403` não apaga o token; durante a revalidação da sessão, o conteúdo protegido permanece bloqueado e a interface informa a restrição. Como a allowlist precede CORS, rejeições de IP não recebem headers CORS; em uma integração cross-origin, o navegador pode apresentar erro de rede em vez de expor esse `403`. A interface atual de mesma origem não tem essa limitação.

### Testes de segurança

Na pasta `backend`:

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Os testes usam credenciais temporárias, sem alterar o `.env` real, e cobrem IPs/CIDRs, proxies confiáveis, spoofing, IPv6, login/JWT, ordem dos middlewares, health check, CORS, TrustedHost, configuração inválida e métricas reais do servidor. As dependências de teste não fazem parte dos requirements de produção.

## Frontend

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

A interface estará em `http://127.0.0.1:5173/sentinel/`. O proxy de desenvolvimento do Vite encaminha `/sentinel-api/api` para `/api` na API local. O build de produção é criado em `frontend/dist/` com `npm run build`.

O backend é organizado por módulos de negócio e casos de uso CQRS-lite. No frontend, módulos React consomem Commands e Queries baseados em RxJS; somente o cliente HTTP compartilhado conhece `fetch`, e somente o serviço de armazenamento de token conhece `sessionStorage`.

## Configuração portátil

As diferenças privadas do backend ficam em `backend/.env` e `backend/apps.yml`. Esses arquivos, o `.env` local do frontend, a virtualenv, dependências Node e builds não são versionados. O frontend versiona `.env.production`, pois seus paths públicos não são sensíveis. Use os arquivos `.env.example` e `apps.example.yml` como modelos locais.

## Endpoints

- `GET /health`: health check protegido pela allowlist de IP.
- `POST /api/auth/token`: recebe `username` e `password` em JSON e retorna o Bearer Token.
- `GET /api/status`: exige `Authorization: Bearer <token>`.
- `GET /api/server/overview`: recursos e identidade atuais do host; exige Bearer Token.
- `GET /api/server/processes?limit=10`: processos com maior consumo, com limite entre 1 e 50; exige Bearer Token.
- `GET /api/requests/overview`: volume, latência, status, top IPs e sistemas.
- `GET /api/requests/timeseries`: série temporal validada por período e bucket.
- `GET /api/requests/recent`: acessos recentes com filtros e limite.
- `GET /api/requests/endpoints`: estatísticas por endpoint normalizado.
- `GET /api/requests/errors`: erros agrupados por sistema, endpoint e status.

Os workflows em `.github/workflows/` somente publicam os arquivos nos destinos configurados; eles não reiniciam serviços nem alteram o Nginx.
