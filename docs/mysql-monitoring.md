# Monitoramento MySQL

O Sentinel conecta ao MySQL somente para ler status, variáveis e metadados. Ele não executa comandos administrativos nem consulta registros das aplicações.

## Usuário recomendado

Crie o usuário manualmente no MySQL, usando uma senha forte e restringindo o host de origem. O exemplo abaixo é apenas documentação; o Sentinel nunca o executa:

```sql
CREATE USER 'sentinel_monitor'@'127.0.0.1' IDENTIFIED BY '<senha-forte>';
```

O monitoramento básico usa `SHOW GLOBAL STATUS`, `SHOW GLOBAL VARIABLES` e os metadados de `information_schema.tables` visíveis ao usuário. Não conceda `SELECT` nas tabelas de negócio apenas para o Sentinel.

`SHOW FULL PROCESSLIST` sem privilégio adicional normalmente mostra somente as conexões do próprio usuário. Para visualizar todas as queries em execução, avalie conceder separadamente o privilégio opcional `PROCESS`:

```sql
GRANT PROCESS ON *.* TO 'sentinel_monitor'@'127.0.0.1';
```

Esse privilégio amplia a visibilidade e não é necessário para overview, taxas, conexões ou InnoDB Buffer Pool. A preview de queries retornada pela API remove literais, oculta comandos com indícios de credenciais e limita o tamanho do texto.

Configure a conexão pelas variáveis `SENTINEL_MYSQL_*` descritas em `backend/.env.example`. A senha deve existir somente no `.env` do servidor.
