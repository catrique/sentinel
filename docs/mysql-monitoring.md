# Monitoramento MySQL / MariaDB com privilégio mínimo

O Sentinel conecta ao MySQL somente para ler status, variáveis e metadados. Ele não executa comandos administrativos nem consulta registros das aplicações.

## Usuário recomendado

Configuração inicial recomendada: um usuário com autenticação e apenas `PROCESS`.
Um administrador cria o usuário manualmente, com uma senha forte e o host de
origem restrito. Os comandos abaixo são documentação; o Sentinel nunca executa
`CREATE USER` ou `GRANT`:

```sql
CREATE USER 'sentinel_monitor'@'127.0.0.1'
IDENTIFIED BY '...';

GRANT PROCESS ON *.* TO 'sentinel_monitor'@'127.0.0.1';
```

Substitua `...` pela senha escolhida fora do repositório. Não são necessários
`ALL PRIVILEGES`, `SELECT ON *.*`, privilégios de escrita/DDL, `FILE`,
`GRANT OPTION` ou privilégios administrativos adicionais. **Não recomendamos
`GRANT SELECT ON *.*` apenas para visualizar tamanhos de bancos.** Qualquer
visibilidade adicional sobre schemas específicos exige uma decisão
administrativa explícita, fora do Sentinel.

## Configuração por `.env`

Configure `backend/.env` no servidor e reinicie o backend:

```dotenv
SENTINEL_MYSQL_ENABLED=true
SENTINEL_MYSQL_HOST=127.0.0.1
SENTINEL_MYSQL_PORT=3306
SENTINEL_MYSQL_USER=sentinel_monitor
SENTINEL_MYSQL_PASSWORD=<secret>
SENTINEL_MYSQL_CONNECT_TIMEOUT=3
SENTINEL_MYSQL_SAMPLE_INTERVAL_SECONDS=5
SENTINEL_MYSQL_PROCESS_NAMES=mysqld,mariadbd
```

`<secret>` é apenas um marcador: use a senha real exclusivamente no `.env` do
servidor. `backend/.env.example` mantém a senha vazia e o monitoramento
desativado. A senha é tratada como `SecretStr`; erros de conexão e de consultas
retornam mensagens fixas, sem SQL, mensagens brutas do driver ou credenciais.
O coletor não registra senhas nem as inclui na API.

## Métricas disponíveis

Com esse usuário, quando suportadas pela versão do servidor:

| Origem | Métricas |
| --- | --- |
| `SHOW GLOBAL VARIABLES` | `version`, `max_connections`, `innodb_page_size` |
| `SHOW GLOBAL STATUS` | `Uptime`, `Threads_connected`, `Threads_running`, `Aborted_connects`, `Questions`/`Queries`, `Com_select`, `Com_insert`, `Com_update`, `Com_delete`, `Slow_queries`, `Bytes_received`, `Bytes_sent` |
| Contadores globais do InnoDB | Páginas totais, de dados, sujas e livres do buffer pool; tamanhos calculados com `innodb_page_size` |
| `SHOW FULL PROCESSLIST` + `PROCESS` | Atividade de outros usuários, tempo de execução e preview sanitizada |
| `psutil` local | PID, nome, CPU e RSS de `mysqld`/`mariadbd` |

`SHOW GLOBAL STATUS` e as variáveis consultadas não exigem `SELECT` nas tabelas
das aplicações. No MySQL, esses comandos exigem apenas conexão, conforme os
manuais de [SHOW STATUS](https://dev.mysql.com/doc/refman/8.4/en/show-status.html)
e [SHOW VARIABLES](https://dev.mysql.com/doc/refman/8.4/en/show-variables.html).
O MariaDB também fornece os contadores por
[SHOW GLOBAL STATUS](https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/show/show-status).

O privilégio `PROCESS` permite visualizar threads de outros usuários em
[MySQL](https://dev.mysql.com/doc/refman/8.4/en/show-processlist.html) e
[MariaDB](https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/show/show-processlist).
Sem ele, uma consulta bem-sucedida pode mostrar apenas as próprias conexões;
o Sentinel não tenta aumentar privilégios. Conexões em `Sleep` e a consulta do
próprio monitor são omitidas. Literais, identificadores entre crases e comentários
são removidos; conteúdo com indícios de credenciais ou escapes ambíguos é
ocultado. A preview tem no máximo 240 caracteres. O módulo não oferece comandos
`KILL`, `SET`, `ALTER`, `FLUSH` ou `RESET`.

As taxas usam deltas entre amostras. A primeira amostra, um contador ausente ou
um contador que diminuiu produz `null`, nunca um zero simulado. `Questions` é
preferido para queries/s, com fallback para `Queries` se estiver ausente.
Contadores InnoDB ausentes também permanecem `null`. CPU/RAM independem dos
privilégios SQL; processo ausente ou inacessível resulta em `process: null`,
preservando `online` quando a conexão SQL funciona.

## Catálogo e falhas parciais

`information_schema.TABLES` expõe apenas objetos visíveis ao usuário, conforme
as [regras de privilégios do INFORMATION_SCHEMA](https://dev.mysql.com/doc/refman/8.4/en/information-schema-introduction.html).
Com apenas `PROCESS`, os schemas/tabelas das aplicações podem não aparecer.
O catálogo não é um inventário completo: exclui schemas internos e deriva os
bancos das tabelas visíveis, sem listar bancos vazios. Tamanhos e contagens são
restritos a esses objetos; linhas InnoDB são estimativas. Metadados numéricos
ausentes permanecem `null`, inclusive totais sem informação suficiente.

Cada consulta é isolada. Falhas de permissão ou suporte em status, variáveis,
processos, schemas ou tabelas não descartam as outras seções. Os endpoints
continuam retornando respostas controladas, com HTTP 200 para clientes autenticados:

| Estado | Significado |
| --- | --- |
| Database `online` | Conexão ativa, mesmo com seções indisponíveis |
| Database `offline` | Falha ao conectar ou perda real da conexão durante a coleta |
| Database `unavailable` | Autenticação recusada, primeira amostra pendente ou falha interna de coleta |
| Database `disabled` | `SENTINEL_MYSQL_ENABLED=false` |
| Seção `available` | Consulta acessível; o catálogo representa somente objetos visíveis |
| Seção `unavailable` | Consulta recusada/não suportada, coleta indisponível ou catálogo sem objetos visíveis |
| Seção `disabled` | Monitoramento desativado |

Catálogo vazio retorna `status: unavailable` e `items: []`: sem privilégios
adicionais, não é possível distinguir ausência real de objetos de falta de
visibilidade. A interface mostra uma mensagem discreta, sem afirmar “0 bancos”.
Já um `PROCESSLIST` acessível sem atividade retorna `available` e `items: []`.
Métricas numéricas indisponíveis aparecem como `—`; valores reais de zero são
preservados, e pontos `null` não são convertidos em zero nos gráficos.

O sampler coleta a cada 5 segundos por padrão e atualiza o catálogo a cada
30 segundos. Uma atualização de catálogo recusada ou vazia invalida os dados
anteriores daquela seção. Uma falha de conexão limpa as seções atuais e a base
de cálculo de taxas; o histórico já coletado permanece em memória (60 amostras).
Exemplo: status global e processos acessíveis com catálogo recusado resultam em
overview/timeseries `online`, processos `available` e schemas/tables `unavailable`.

## Validação focada

Em `backend`, execute `.venv\Scripts\python.exe -m unittest tests.test_database_monitoring -v`.
Os testes simulam respostas/erros do driver para cobrir o pipeline real de
cliente, coletor, sampler e API: catálogo recusado/vazio, processos, perda de
conexão, invalidação de cache, contadores ausentes e proteção de senhas.
Eles não conectam a um servidor de produção nem alteram usuários ou privilégios.
