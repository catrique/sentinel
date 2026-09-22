# Frontend do Sentinel

Fundação visual em React, TypeScript e CSS Modules. Somente autenticação e status consomem a API real. Métricas, sistemas, eventos e configurações são demonstrações tipadas.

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
| `/sentinel/` | Visão geral, recursos e tráfego demonstrativos |
| `/sentinel/applications` | Sistemas com busca local |
| `/sentinel/applications/:applicationId` | Processo, latência, endpoints, erros e recursos |
| `/sentinel/requests` | Tráfego HTTP e filtros locais da amostra |
| `/sentinel/database` | Métricas e operações lentas sem conteúdo SQL |
| `/sentinel/security` | Origens suspeitas e alvos demonstrativos |
| `/sentinel/settings` | Configurações em leitura, sem persistência |

As páginas internas só são renderizadas depois de uma resposta válida de `GetStatusQuery`. O login usa `AuthenticateUserQuery` e guarda o token pelo `AuthService` e `TokenStorageService`. O cliente HTTP centraliza o Bearer e limpa a sessão em um 401, notificando a interface. Refresh revalida a sessão. Falhas de conexão mostram uma opção de tentar novamente sem liberar o conteúdo protegido.

O indicador Online representa a validação feita na sessão; não há polling ou coleta contínua.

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
    ├── dashboard/
    ├── requests/
    ├── database/
    ├── security/
    └── settings/
```

Os módulos visuais possuem `models/`, `mocks/`, `pages/` e componentes específicos em `components/`. Cada componente ou página tem sua própria pasta, arquivo TSX e CSS Module. O componente raiz fica em `app/App/` para seguir a mesma convenção.

Os mocks são entradas tipadas para apresentação. As tabelas e cards recebem dados via props; a integração futura pode substituir as fontes nas páginas por Queries. IPs demonstrativos usam blocos reservados para documentação. Nenhuma ação de bloqueio ou configuração de infraestrutura é executada.

## Dependências adicionadas

- `react-router-dom@7.18.4`: navegação e rotas autenticadas.
- `lucide-react@1.47.0`: ícones pontuais.

## Validação realizada

Typecheck e build aprovados. O build de produção foi exercitado no navegador com a API existente em processo local isolado e credenciais temporárias, sem alterar arquivos privados.

Foram verificados login válido e inválido, Bearer, logout, refresh, sessão inválida, 401 com corpo não JSON, indisponibilidade e recuperação, todas as rotas, busca, filtros e navegação responsiva em 1366, 1920, 768 e 390 px. Nenhum erro de execução no navegador e nenhuma violação apontada pela auditoria automatizada axe WCAG A/AA nas páginas verificadas.

`fetch` permanece apenas em `HttpClientService`, e `sessionStorage` apenas em `TokenStorageService`. Não há novas chamadas de API além das rotas existentes de autenticação e status.
