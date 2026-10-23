# MySQL e MariaDB no Sentinel 2.0

O monitor lê apenas tabelas e estado de servidor; ao abrir a própria conexão, define `time_zone='+00:00'` somente nessa sessão para serializar `TIMESTAMP` corretamente. Não altera o fuso global nem dados de negócio. O resumo roda a cada `SENTINEL_MYSQL_SAMPLE_INTERVAL_SECONDS=60`; o ranking de SQL roda independentemente a cada `SENTINEL_MYSQL_RANKING_INTERVAL_SECONDS=300`. Requests HTTP leem snapshots em memória e não abrem conexões MySQL. Uma coleta faz uma conexão para status, variáveis e process list; o ranking usa outra conexão, quando chega seu intervalo.

```dotenv
SENTINEL_MYSQL_ENABLED=true
SENTINEL_MYSQL_HOST=127.0.0.1
SENTINEL_MYSQL_PORT=3306
SENTINEL_MYSQL_USER=sentinel_monitor
SENTINEL_MYSQL_PASSWORD=...
SENTINEL_MYSQL_SAMPLE_INTERVAL_SECONDS=60
SENTINEL_MYSQL_RANKING_INTERVAL_SECONDS=300
SENTINEL_MYSQL_COST_THRESHOLD_MS=500
```

`SHOW GLOBAL STATUS`, `SHOW GLOBAL VARIABLES` e `SHOW FULL PROCESSLIST` fornecem uptime, versão, conexões, queries/s, atividade e rede. CPU/RAM do processo local vêm de `psutil`; se o PID não puder ser lido, retornam `null`. Taxas são `null` na primeira amostra e após reset de contador; zero só quando duas amostras válidas mostram nenhuma variação. `PROCESS` permite ver conexões de outros usuários; sem esse privilégio o MySQL pode mostrar apenas as do monitor.

Para o ranking, conceda somente `SELECT` na tabela `performance_schema.events_statements_summary_by_digest`, se disponível. Ausência de permissão desativa só o ranking. O Sentinel não ativa instrumentos do Performance Schema nem faz `EXPLAIN`, `FLUSH`, `RESET`, DDL ou consultas em tabelas de negócio. O ranking é acumulado desde o último reset do Performance Schema: total, média, máximo, execuções, linhas examinadas e retornadas, erros e warnings. Timers em picosegundos são convertidos para milissegundos. `COMMIT`, `ROLLBACK`, `BEGIN`, `START`, `SAVEPOINT` e `SET` aparecem em `transactional_items`, separados de `items`. A coleta faz três consultas limitadas, ordenadas diretamente por tempo total, tempo médio e execuções; cada uma busca até 501 linhas e mantém até 500. Isso evita que uma média alta seja descartada pelo corte de tempo total. `coverage_limited` sinaliza que algum critério excedeu esse limite. As consultas ocorrem apenas no intervalo de ranking configurado, por padrão 300 segundos, e a API lê o snapshot em memória. `sampled_at` mostra a idade do snapshot.

A conexão de leitura usa fuso de sessão UTC. Como `FIRST_SEEN` e `LAST_SEEN` são colunas `TIMESTAMP`, os valores recebidos sem `tzinfo` pelo driver são anotados como UTC antes da serialização; o frontend exibe os instantes em `America/Sao_Paulo`. Confira no servidor real o valor de `@@session.time_zone`, o tipo das colunas e um horário conhecido antes de concluir a validação operacional.

Textos de SQL são normalizados e mascarados antes da API; comandos potencialmente sensíveis ficam ocultos. Credenciais usam `SecretStr`; logs de erro não incluem mensagens brutas do driver. `/api/database/overview`, `/timeseries`, `/processes` e `/query-digests` permanecem protegidos por JWT e allowlist de IP. Endpoints de schemas, tabelas, índices, I/O por tabela e InnoDB Buffer Pool foram removidos.

Textos SQL são normalizados antes da API. Literais string, números e comentários são removidos; identificadores entre crases, como schema, tabela e coluna, permanecem. Comandos de gestão de credenciais são ocultados por inteiro. `digest` é identificador estatístico opaco do Performance Schema, não texto SQL.

Cada digest expõe `origin`, `source_application`, `source_identification_method`, `source_confidence` e `endpoint`. Sentinel só classifica assinatura de seus coletores como `origin=sentinel`; os demais ficam `unidentified`, com aplicação nula e endpoint `Não identificado`. Schema não prova aplicação. Performance Schema global não fornece usuário/host por digest nem associação HTTP, portanto não atribua por coincidência temporal. Instrumentação opcional futura pode propagar `application_id`, `endpoint` e `trace_id`, sem persistir SQL ou requisições.

SQL/digests e eventos HTTP individuais não são persistidos no SQLite.
