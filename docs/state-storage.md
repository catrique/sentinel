# Persistência local

Sentinel mantém o SQLite fora da árvore do deploy. `SENTINEL_DATA_DIR` define diretório padrão; `SENTINEL_STATE_DB_PATH` pode definir caminho completo do arquivo. Linux usa `~/.local/share/sentinel` por padrão. Para serviço dedicado, configure `/var/lib/sentinel` e conceda acesso somente ao usuário Sentinel.

SQLite usa WAL, `synchronous=FULL`, migrations versionadas e backup consistente diário pela API SQLite `backup()`. O backup substitui arquivo via rename atômico e mantém permissões privadas. Configure caminho e intervalo com `SENTINEL_STATE_BACKUP_PATH` e `SENTINEL_STATE_BACKUP_INTERVAL_SECONDS`. O armazenamento guarda apenas agregados de CPU, RAM, disco, rede, MySQL e HTTP; estado de disponibilidade, incidentes e checkpoints necessários para continuar leitura incremental.

O checkpoint Nginx usa dispositivo, inode, offset, tamanho do marcador e SHA-256 do trecho final; não guarda bytes literais do log. A migration 3 substitui marcadores antigos pelo digest sem perder a posição de retomada. Bancos e backups produzidos antes dessa migration podem conter bytes antigos em páginas livres ou arquivos WAL; inspecione cópias antigas antes de distribuí-las e planeje a renovação dos backups e a compactação do banco em uma janela operacional autorizada.

Tráfego tem contadores por hora e dia. Métricas do host e MySQL mantêm soma, quantidade, mínimo, máximo e último valor por hora e dia. Padrões: 90 dias para agregados horários e 365 dias para agregados diários e eventos. `SENTINEL_STATE_HOURLY_RETENTION_DAYS` e `SENTINEL_STATE_RETENTION_DAYS` ajustam retenção. Sentinel também aplica limpeza periódica durante execução.

Não grave linhas HTTP, URLs, IPs de visitantes, consultas SQL, digests ou acessos individuais em SQLite. A janela de acessos recentes e Top Queries existe apenas em memória. Snapshots de agentes remotos passam por allowlist de campos agregados antes de persistência.

Disponibilidade só abre incidente após transição observada de `online`/`degraded` para `offline`. Estado `unknown` encerra continuidade sem duração confirmada. Recuperação observada fecha incidente e calcula duração entre as observações; o resultado representa intervalo amostrado, não instante exato da queda.
