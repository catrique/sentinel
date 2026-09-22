# Frontend do Sentinel

Interface React, TypeScript e CSS Modules. Autenticação, status, recursos do host, processos e tráfego HTTP do Nginx consomem a API real; sistemas, banco de dados, segurança e configurações continuam como demonstrações tipadas.

## Executar e verificar

```bash
npm ci
npm run dev
npm run typecheck
npm run build
```

A API existente deve estar em `127.0.0.1:9000` para login local. Por padrão, o frontend é servido em `/sentinel/` e consome `/sentinel-api/api`; durante o desenvolvimento, o proxy do Vite remove `/sentinel-api` e encaminha a requisição para a API local.

O build de produção usa o `.env.production` versionado. Configurações locais podem ser mantidas em um arquivo `.env` ignorado pelo Git, usando o `.env.example` como referência:

```dotenv
VITE_APP_BASE_PATH=/sentinel/
VITE_API_BASE_URL=/sentinel-api/api
```

## Rotas

| Rota | Conteúdo |
| --- | --- |
| `/sentinel/login` | Login real |
| `/sentinel/` | Visão geral com CPU, RAM, disco e uptime reais |
| `/sentinel/server` | Recursos, rede, load average e processos reais do host |
| `/sentinel/applications` | Sistemas com busca local |
| `/sentinel/applications/:applicationId` | Processo, latência, endpoints, erros e recursos |
| `/sentinel/requests` | Tráfego HTTP real, latência, status, endpoints e erros do Nginx |
| `/sentinel/database` | Métricas e operações lentas sem conteúdo SQL |
| `/sentinel/security` | Origens suspeitas e alvos demonstrativos |
| `/sentinel/settings` | Configurações em leitura, sem persistência |

As páginas internas só são renderizadas depois de uma resposta válida de `GetStatusQuery`. O login usa `AuthenticateUserQuery` e guarda o token pelo `AuthService` e `TokenStorageService`. O cliente HTTP centraliza o Bearer e limpa a sessão em um 401, notificando a interface. Refresh revalida a sessão. Falhas de conexão mostram uma opção de tentar novamente sem liberar o conteúdo protegido.

O indicador Online da navegação representa a validação feita na sessão. O módulo de servidor consulta o overview a cada 5 segundos e os processos a cada 10 segundos. O módulo de requests atualiza overview/recentes em 5 segundos, série temporal em 10 segundos e endpoints/erros em 15 segundos. Ambos preservam a última amostra válida durante falhas e cancelam as subscriptions ao desmontar.

## Organização

```text
src/
├── app/
│   ├── App/                    # Rotas e estados da sessão
│   ├── main.tsx
│   └── global.css              # Reset, fonte, tokens e elementos globais
├── core/auth/                  # Armazenamento de token
├── environments/
│   ├── configuration.ts        # Defaults e normalização de paths
│   ├── environment.ts          # Configuração derivada das variáveis Vite
│   └── platform.mock.ts        # Nó e ambiente demonstrativos
├── layouts/AuthenticatedLayout/
├── shared/
│   ├── components/             # Um componente e CSS Module por pasta
│   ├── models/
│   ├── navigation/
│   ├── networking/             # CQRS-lite preservado
│   └── utils/
└── modules/
    ├── auth/                   # LoginForm, LoginPage, hook de sessão e Query
    ├── status/queries/         # GetStatusQuery existente
    ├── applications/           # Listagem e detalhe
    ├── dashboard/              # Recursos reais e demais painéis demonstrativos
    ├── requests/               # Queries, polling e observabilidade HTTP real
    ├── database/
    ├── security/
    ├── server/                 # Queries, polling, página e componentes do host
    └── settings/
```

Os módulos visuais possuem `models/`, `pages/` e componentes específicos em `components/`; módulos ainda demonstrativos também mantêm `mocks/`. Cada componente ou página tem sua própria pasta, arquivo TSX e CSS Module. O componente raiz fica em `app/App/` para seguir a mesma convenção.

Os mocks restantes são entradas tipadas para apresentação. Requests não utiliza mais dados demonstrativos: filtros, tabelas e agregações são fornecidos pelas Queries do módulo. Nenhuma ação de bloqueio ou configuração de infraestrutura é executada.

## Dependências adicionadas

- `react-router-dom@7.18.4`: navegação e rotas autenticadas.
- `lucide-react@1.47.0`: ícones pontuais.

## Validação realizada

Typecheck e build aprovados. O build de produção foi exercitado no navegador com a API existente em processo local isolado e credenciais temporárias, sem alterar arquivos privados.

Foram verificados login válido e inválido, Bearer, logout, refresh, sessão inválida, 401 com corpo não JSON, indisponibilidade e recuperação, todas as rotas, busca, filtros e navegação responsiva em 1366, 1920, 768 e 390 px. Nenhum erro de execução no navegador e nenhuma violação apontada pela auditoria automatizada axe WCAG A/AA nas páginas verificadas.

`fetch` permanece apenas em `HttpClientService`, e `sessionStorage` apenas em `TokenStorageService`. As queries conhecem somente paths relativos `/server/*` e `/requests/*`; a URL de infraestrutura continua centralizada na configuração do ambiente.
