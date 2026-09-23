# Monitoramento MySQL / MariaDB com privilégio mínimo

O módulo Database é estritamente de observabilidade. Ele lê status, catálogo,
process list e, quando autorizado, resumos do Performance Schema. Não executa
queries de negócio, `EXPLAIN`, `KILL`, escrita, DDL, `FLUSH`, `RESET`, mudança de
configuração ou reinício. O Sentinel também nunca cria usuários, views ou grants.

## Configuração

```dotenv
SENTINEL_MYSQL_ENABLED=true
SENTINEL_MYSQL_HOST=127.0.0.1
SENTINEL_MYSQL_PORT=3306
SENTINEL_MYSQL_USER=sentinel_monitor
SENTINEL_MYSQL_PASSWORD=<secret>
SENTINEL_MYSQL_CONNECT_TIMEOUT=3
SENTINEL_MYSQL_SAMPLE_INTERVAL_SECONDS=5
SENTINEL_MYSQL_PROCESS_NAMES=mysqld,mariadbd
SENTINEL_MYSQL_METADATA_VIEW=
SENTINEL_MYSQL_COLUMN_METADATA_VIEW=
SENTINEL_MYSQL_INDEX_METADATA_VIEW=
```

A senha permanece somente no `.env` do servidor e é tratada como `SecretStr`.
Mensagens da API e logs não copiam SQL do driver, DSN ou credenciais. O cliente
usa `PyMySQL[rsa]`; o extra instala o suporte necessário para autenticação RSA de
`sha256_password`/`caching_sha2_password`.

## Níveis de acesso

### Nível 1 — básico (`PROCESS`)

Criação e concessão são ações manuais do administrador:

```sql
CREATE USER 'sentinel_monitor'@'127.0.0.1' IDENTIFIED BY '...';
GRANT PROCESS ON *.* TO 'sentinel_monitor'@'127.0.0.1';
```

Com o privilégio atual, o Sentinel coleta:

- versão, uptime, conexões e contadores globais;
- queries/s, slow queries, rede e InnoDB Buffer Pool;
- CPU e RSS do processo `mysqld`/`mariadbd` via `psutil`;
- `SHOW FULL PROCESSLIST`, incluindo conexões abertas e `Sleep`.

`PROCESS` permite enxergar threads de outros usuários. Sem ele, o servidor pode
mostrar somente as conexões do próprio monitor. O Sentinel nunca tenta corrigir
isso automaticamente.

Conexões são classificadas como `executing`, `sleep`, `daemon` ou `other`.
`Sleep` é conexão ociosa e não é tratada como query lenta. O host é exibido
exatamente como retornado pelo servidor; não há WHOIS nem reverse DNS.

### Nível 2 — Performance Schema (opcional)

Os endpoints de digests e I/O testam acesso e colunas em tempo de execução.
MySQL e MariaDB podem expor conjuntos diferentes; coluna ausente vira `null` e
somente a seção afetada fica indisponível. Para ler tabelas do Performance Schema,
o MySQL exige `SELECT`; privilégios de `UPDATE`/`DROP` não são necessários e não
devem ser concedidos. Consulte as
[características oficiais das tabelas](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-table-characteristics.html).

Se a versão instalada contiver as tabelas, o administrador pode conceder apenas:

```sql
GRANT SELECT ON performance_schema.events_statements_summary_by_digest
TO 'sentinel_monitor'@'127.0.0.1';

GRANT SELECT ON performance_schema.table_io_waits_summary_by_table
TO 'sentinel_monitor'@'127.0.0.1';
```

Valide antes com `SHOW TABLES FROM performance_schema LIKE ...`, pois nome,
colunas, instrumentação habilitada e possibilidade de grant variam por produto e
versão. O Sentinel não habilita consumers/instruments nem executa `UPDATE` nas
tabelas `setup_*`.

`events_statements_summary_by_digest` fornece query normalizada, execuções,
tempo total/médio/máximo, linhas examinadas/retornadas, erros, warnings e, quando
existirem, primeira/última ocorrência. Esses números são acumulados desde o
startup ou reset do Performance Schema, não “hoje”. A documentação do
[digest no MariaDB](https://mariadb.com/docs/server/reference/system-tables/performance-schema/performance-schema-tables/performance-schema-events_statements_summary_by_digest-table)
descreve a mesma natureza acumulada.

- **Execuções**: quantidade de statements agrupados naquele digest.
- **Média**: custo típico por execução (`AVG_TIMER_WAIT`).
- **Máximo**: pior execução observada (`MAX_TIMER_WAIT`).
- **Tempo total**: custo agregado (`SUM_TIMER_WAIT`), útil para achar queries
  rápidas que, repetidas muitas vezes, consomem grande parte do tempo.

Timers do Performance Schema são picosegundos. O backend centraliza a conversão
em `performance_schema_timer_to_ms`: `ms = ps / 1.000.000.000`; todos os campos
da API já usam o sufixo `_ms`.

`table_io_waits_summary_by_table` fornece operações, leituras, escritas,
`INSERT`, `UPDATE`, `DELETE` e tempo acumulado por tabela. Também são contadores
desde startup/reset, não taxas nem valores diários.

### Nível 3 — metadados de schemas, tabelas, colunas e índices

`information_schema.TABLES` respeita a visibilidade do usuário. Apenas `PROCESS`
normalmente não revela tabelas das aplicações; por isso a seção pode ficar
indisponível mesmo com o overview online. Não recomendamos `SELECT ON *.*`.

O Sentinel soma `DATA_LENGTH`, `INDEX_LENGTH` e `DATA_FREE` por schema e nunca
executa `COUNT(*)` em tabelas de negócio. `TABLE_ROWS` é exibido como **Linhas
estimadas**, pois é estimativa para InnoDB. Schemas internos são excluídos por
padrão: `information_schema`, `performance_schema`, `mysql` e `sys`.

Há duas alternativas manuais:

1. Conceder algum privilégio somente nos schemas/tabelas cujo metadata possa ser
   visível. Isso deve ser decidido por banco; não use um grant global por
   conveniência.
2. Configurar views administrativas dedicadas, com `SQL SECURITY DEFINER`, que
   exponham exclusivamente metadados. Essa é a opção indicada quando o monitor
   não deve receber nenhum privilégio nos bancos de negócio.

O MySQL documenta que uma view `SQL SECURITY DEFINER` verifica os objetos
subjacentes com os privilégios do definer e exige do consumidor apenas o
privilégio apropriado na view. Veja
[CREATE VIEW](https://dev.mysql.com/doc/refman/8.4/en/create-view.html). O script
abaixo é uma sugestão para validação manual em homologação. O Sentinel **não
executa** este script e não cria banco, view, usuário ou grant:

```sql
CREATE DATABASE IF NOT EXISTS sentinel_observability;

CREATE ALGORITHM = TEMPTABLE
SQL SECURITY DEFINER
VIEW sentinel_observability.table_metadata AS
SELECT
    TABLE_SCHEMA AS schema_name,
    TABLE_NAME AS table_name,
    ENGINE AS engine,
    TABLE_ROWS AS rows_estimate,
    DATA_LENGTH AS data_bytes,
    INDEX_LENGTH AS index_bytes,
    DATA_FREE AS data_free_bytes
FROM information_schema.TABLES
WHERE TABLE_SCHEMA NOT IN ('information_schema', 'performance_schema', 'mysql', 'sys');

CREATE ALGORITHM = TEMPTABLE
SQL SECURITY DEFINER
VIEW sentinel_observability.column_metadata AS
SELECT
    TABLE_SCHEMA AS table_schema,
    TABLE_NAME AS table_name,
    COLUMN_NAME AS column_name,
    ORDINAL_POSITION AS ordinal_position,
    DATA_TYPE AS data_type,
    COLUMN_TYPE AS column_type,
    IS_NULLABLE AS is_nullable,
    COLUMN_KEY AS column_key,
    EXTRA AS extra
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA NOT IN ('information_schema', 'performance_schema', 'mysql', 'sys');

CREATE ALGORITHM = TEMPTABLE
SQL SECURITY DEFINER
VIEW sentinel_observability.index_metadata AS
SELECT
    TABLE_SCHEMA AS table_schema,
    TABLE_NAME AS table_name,
    INDEX_NAME AS index_name,
    NON_UNIQUE AS non_unique,
    SEQ_IN_INDEX AS seq_in_index,
    COLUMN_NAME AS column_name,
    INDEX_TYPE AS index_type
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA NOT IN ('information_schema', 'performance_schema', 'mysql', 'sys');

GRANT SELECT ON sentinel_observability.table_metadata
TO 'sentinel_monitor'@'127.0.0.1';

GRANT SELECT ON sentinel_observability.column_metadata
TO 'sentinel_monitor'@'127.0.0.1';

GRANT SELECT ON sentinel_observability.index_metadata
TO 'sentinel_monitor'@'127.0.0.1';
```

Depois configure:

```dotenv
SENTINEL_MYSQL_METADATA_VIEW=sentinel_observability.table_metadata
SENTINEL_MYSQL_COLUMN_METADATA_VIEW=sentinel_observability.column_metadata
SENTINEL_MYSQL_INDEX_METADATA_VIEW=sentinel_observability.index_metadata
```

Os nomes aceitam estritamente `schema.view` com letras, números, `_` ou `$`; não
são derivados de parâmetros da API. Cada view deve manter os aliases mostrados
no exemplo. Na fonte de tabelas, `auto_increment`, `create_time` e `update_time`
ficam `null`. A view de colunas omite deliberadamente `COLUMN_DEFAULT`: defaults
podem conter informação operacional ou sensível, portanto a API devolve
`default: null` e a interface mostra “Não exposto”.

`SQL SECURITY DEFINER` faz a consulta subjacente usar os privilégios do usuário
definer, enquanto `sentinel_monitor` recebe `SELECT` somente nas três views. O
DBA deve usar um definer administrativo controlado e estável, limitar a projeção
às colunas acima e revisar a definição após upgrades. As views retornam estrutura
do catálogo; não projetam nenhuma coluna ou registro das tabelas de aplicação.

Antes de usar em produção, o DBA deve confirmar que a versão aceita a view sobre
`information_schema`, revisar o definer e executar `SELECT` como
`sentinel_monitor`. Se a versão/fornecedor rejeitar ou não aplicar corretamente
o contexto do definer, deixe as variáveis de view vazias; o Sentinel tenta as
fontes padrão de `information_schema`, reporta indisponibilidade por seção e não
força a solução nem cria tabela materializada.

Colunas e índices são coletados em lote junto do catálogo, no máximo a cada 30
segundos. Não há uma consulta de metadata por tabela. Índices compostos preservam
`SEQ_IN_INDEX`; a interface mostra a posição e não afirma que um índice resolve
uma query.

## API, paginação e cache

Endpoints preservados e evoluídos:

- `GET /api/database/overview`
- `GET /api/database/timeseries`
- `GET /api/database/schemas`
- `GET /api/database/tables`
- `GET /api/database/processes`

Endpoints novos:

- `GET /api/database/query-digests`
- `GET /api/database/table-activity`
- `GET /api/database/query-digests/{digest}`
- `GET /api/database/tables/{schema}/{table}`
- `GET /api/database/tables/{schema}/{table}/queries`

Catálogo, conexões e insights aceitam filtro, ordenação e páginas de 25, 50 ou
100 itens; o backend limita `page_size` a 100. Digests usam `COUNT`, `LIMIT` e
`OFFSET` no servidor e nunca retornam a tabela inteira. Nomes de coluna usados em
`ORDER BY` vêm de allowlists, não da concatenação direta de parâmetros.

Overview, timeseries e process list atualizam a cada 5 segundos. Catálogo atualiza
a cada 30 segundos. Digests e I/O usam polling de 20 segundos e cache curto por
combinação de filtros, impedindo consultas duplicadas de múltiplos renders. Não
há Redis, banco histórico, Elasticsearch ou persistência local.

O detalhe de tabela é resolvido contra a whitelist do catálogo já coletado;
`schema` e `table` da URL nunca são interpolados em SQL. O detalhe de digest usa
filtro parametrizado pelo hash. A correlação “queries que utilizam esta tabela”
analisa em memória uma página candidata limitada a 100 digests, sem consulta por
linha e sem varredura global pesada.

## Análise estrutural dos digests

O backend usa SQLGlot no dialeto MySQL para construir uma AST somente a partir do
`DIGEST_TEXT` sanitizado. O parser não recebe conexão e o fluxo nunca executa a
query, `EXPLAIN` ou `EXPLAIN ANALYZE`. Estruturas são armazenadas em um cache LRU
em memória, limitado a 512 digests/hashes.

Quando suportado pelo statement, a análise retorna tipo, schemas, tabelas,
aliases, colunas selecionadas, condições de `WHERE`, tipo/condição dos `JOINs`,
`GROUP BY`, `ORDER BY`, `LIMIT`, presença de subqueries e nomes de CTEs. Aliases
são resolvidos apenas quando apontam para uma tabela identificada; referências
sem qualificador não são atribuídas por suposição. `SELECT *` continua sendo `*`.
`COMMIT`, `ROLLBACK`, `BEGIN`/transação, `SET` e `USE` são “não aplicáveis”, não
falhas. SQL específico não reconhecido degrada somente a estrutura e mantém as
métricas do digest visíveis.

Os filtros de tabela e coluna na análise operam sobre a estrutura parseada da
página já carregada. A correlação inversa usa as referências parseadas para abrir
a tabela. Para `WHERE` e `JOIN`, o backend compara colunas resolvidas com a
metadata de índices disponível e apenas informa correspondências, preservando a
ordem de índices compostos. Ele nunca recomenda nem cria índice.

## Segurança das queries

`SHOW FULL PROCESSLIST` nunca é devolvido em formato bruto. Strings, números,
hexadecimais, comentários e identificadores entre crases são substituídos;
statements com termos de credencial ou escapes ambíguos são ocultados por
completo. A preview de conexão tem no máximo 240 caracteres.

Para analytics, a fonte principal é `DIGEST_TEXT`, que já normaliza literais. O
Sentinel ainda substitui strings, números, hexadecimais e comentários antes do
parse e limita a 500 caracteres. A AST substitui qualquer literal remanescente
por `?`. Assim, `WHERE id = ?` não permite descobrir qual ID foi consultado — isso
é intencional. O Sentinel não lê `events_statements_history`, bind parameters ou
dados de linhas.

## Diagnóstico manual somente leitura

```sql
SHOW GLOBAL STATUS LIKE 'Uptime';
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL VARIABLES LIKE 'version';
SHOW PROCESSLIST;
SELECT * FROM performance_schema.events_statements_summary_by_digest LIMIT 1;
SELECT * FROM performance_schema.table_io_waits_summary_by_table LIMIT 1;
SELECT * FROM sentinel_observability.table_metadata LIMIT 1;
SELECT * FROM sentinel_observability.column_metadata LIMIT 1;
SELECT * FROM sentinel_observability.index_metadata LIMIT 1;
```

Falha de uma consulta é isolada. Catálogo sem visibilidade, digest sem permissão
ou I/O ausente não derruba overview, gráficos, process list nem outras seções.
As capabilities `catalog_visibility`, `column_metadata`, `index_metadata`,
`processlist`, `statement_digest` e `table_io_stats` refletem o que foi
efetivamente acessível na execução atual.

## Validação focada

Em `backend`, execute somente `python -m unittest
tests.test_database_inspection -v` para o parser/cache/correlação. Os testes não
conectam ao MySQL real nem alteram privilégios.
