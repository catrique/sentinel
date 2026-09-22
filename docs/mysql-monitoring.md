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

Instale as dependências no mesmo ambiente Python usado pelo processo do backend:

```sh
cd backend
python -m pip install -r requirements.txt
```

O requisito é `PyMySQL[rsa]==1.1.2`. O extra `rsa` instala `cryptography`,
necessário para autenticação `sha256_password`/`caching_sha2_password` quando
há troca RSA. Sem ele, o próprio `pymysql.connect()` pode lançar `RuntimeError`
antes de executar qualquer consulta. Essa falha foi reproduzida durante o
diagnóstico real; a dependência ausente não tem relação com o privilégio
`PROCESS`. Não é preciso trocar o plugin de autenticação nem ampliar grants.
Consulte a [instalação oficial do PyMySQL](https://pymysql.readthedocs.io/en/latest/user/installation.html).
Após atualizar as dependências, reinicie o backend para carregar a biblioteca.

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
Contadores InnoDB ausentes também permanecem `null`. O tamanho da página pode
vir de `innodb_page_size` nas variáveis ou `Innodb_page_size` no status. Uma
inconsistência transitória entre páginas livres e totais deixa o percentual
indisponível, preservando as demais métricas.

O cliente usa `DictCursor` e normaliza nomes de colunas e contadores sem
distinção de maiúsculas/minúsculas. Linhas em tuplas, se recebidas, são mapeadas
pela descrição do cursor. Valores `NULL`, vazios, `ON`/`OFF`, negativos,
fracionários e não finitos não viram contadores: retornam `null`. Strings
numéricas, inteiros, bytes e valores `Decimal` inteiros são aceitos.

CPU/RAM são coletadas mesmo quando a conexão SQL falha. O processo é procurado
por nome e, como fallback, pelo basename do executável, respeitando os nomes
configurados (case-insensitive, sem sufixo `.exe`). Não são lidos cmdline ou env,
nem expostos paths completos. Havendo vários candidatos, a preferência é por
um candidato cujo pai não seja outro candidato; depois, pelo mais antigo e
menor PID. Essa seleção é mantida até o processo sair, sem somar instâncias.

PID/nome identificados são preservados se CPU ou memória forem inacessíveis;
somente esses campos viram `null`. A primeira leitura de CPU serve de priming
e retorna `null`; a próxima coleta periódica usa o delta do psutil, sem sleep
na request. A RAM usa RSS em bytes. Sem processo identificável, `process` é
`null`, sem prejudicar as métricas SQL.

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
| Database `online` | Conexão ativa e ao menos uma métrica básica válida, mesmo com seções opcionais indisponíveis |
| Database `offline` | Falha ao conectar ou perda real da conexão durante a coleta |
| Database `unavailable` | Autenticação recusada, dependência ausente, primeira amostra pendente ou nenhuma métrica básica válida |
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
anteriores daquela seção. Uma falha de conexão limpa as seções SQL atuais e a base
de cálculo de taxas; o histórico já coletado permanece em memória (60 amostras).
Exemplo: status global e processos acessíveis com catálogo recusado resultam em
overview/timeseries `online`, processos `available` e schemas/tables `unavailable`.

## Diagnóstico manual

No servidor do backend, conecte sem colocar a senha na linha de comando:

```sh
mysql -h 127.0.0.1 -P 3306 -u sentinel_monitor -p
```

No prompt MySQL/MariaDB, execute apenas leituras:

```sql
SHOW GLOBAL STATUS LIKE 'Uptime';
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Queries';
SHOW GLOBAL VARIABLES LIKE 'max_connections';
SHOW GLOBAL VARIABLES LIKE 'version';
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_pages%';
SHOW GLOBAL VARIABLES LIKE 'innodb_page_size';
SHOW PROCESSLIST;
```

Esses comandos não exigem um schema de negócio. `SHOW PROCESSLIST` manual pode
conter SQL de aplicações: não publique sua saída sem remover dados sensíveis.

Para o backend gerenciado por PM2:

```sh
pm2 logs sentinel-api
```

Os logs identificam `operation=connection`, `global_status`, `global_variables`,
`processlist`, `catalog.schemas`, `catalog.tables`, `innodb`, `process.cpu`,
`process.memory` ou `collector.overview`, com tipo de exceção e resumo técnico.
Falhas de parsing podem acrescentar `.rows`/`.columns`. O resumo é construído
a partir de códigos conhecidos, tipos de validação e função/linha; mensagens
brutas, inputs do Pydantic, SQL, DSN, credenciais e traceback completo não são
registrados. A mesma falha não é repetida a cada intervalo; mudanças e
recuperações são registradas. Detalhes técnicos não vão para API/frontend.

- `connection` + `RuntimeError` + `cryptography`: instalar as dependências acima
  no ambiente efetivamente utilizado pelo PM2 e reiniciar o backend.
- `connection` + código `1045`/`1698`: autenticação recusada; conferir manualmente
  usuário, senha e correspondência do host da conta. Não é uma limitação de
  leitura de métricas. A aplicação não modifica `.env` nem grants.
- Código `2003`/timeout: servidor inacessível; status `offline`.
- `catalog.*` + `1142`/`1227`: somente o catálogo fica indisponível.
- `process.*` + `AccessDenied`: somente o dado do sistema operacional afetado
  fica indisponível; não é necessário ampliar privilégios SQL.

Depois de corrigida a causa, o sampler tenta novamente no próximo intervalo
e retorna automaticamente a `online` quando consegue ler métricas básicas.

## Validação focada

Em `backend`, execute `.venv\Scripts\python.exe -m unittest tests.test_database_monitoring -v`.
Os testes simulam respostas/erros do driver para cobrir o pipeline real de
cliente, coletor, sampler e API: catálogo recusado/vazio, processos, perda de
conexão, invalidação de cache, contadores ausentes e proteção de senhas.
Eles não conectam a um servidor de produção nem alteram usuários ou privilégios.
