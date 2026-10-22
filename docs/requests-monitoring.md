# Requests Nginx no Sentinel 2.0

Sentinel lê apenas logs JSON Lines com `log_format sentinel_json`. Veja [configuração de exemplo](../deploy/nginx-sentinel.conf.example). `$uri` evita gravar query strings. O campo `$host` associa a requisição ao domínio. O processo não pede root nem altera Nginx ou permissões.

Arquivos `access_log ... sentinel_json` descobertos nas configurações Nginx são lidos separadamente a cada `SENTINEL_NGINX_SAMPLE_INTERVAL_SECONDS` (padrão 15 s). Se a configuração não for legível, informe `SENTINEL_NGINX_ACCESS_LOG` no `.env`. Use grupo ou ACL de leitura para os arquivos e travessia dos diretórios; reaplique a ACL quando o Nginx rotacionar logs. Ausência, permissão negada, arquivo vazio e cobertura parcial têm estados distintos na API. O diagnóstico em `/api/diagnostics/collectors` mostra o último check.

Cada arquivo tem checkpoint SQLite com dispositivo, inode, offset e marcador de conteúdo. Sentinel retoma do checkpoint após reinício, lê o fim do arquivo rotacionado por renomeação quando ele ainda existe e detecta truncamento/copytruncate. Se parte do histórico desapareceu, `truncated` indica cobertura parcial. Checkpoint e agregados diários entram na mesma transação, evitando contar de novo após reinício. Não se guardam linhas HTTP completas no SQLite.

`GET /api/requests/overview`, timeseries, endpoints, erros e acessos recentes usam o snapshot de eventos em memória. A memória retém no máximo `SENTINEL_NGINX_MAX_EVENTS`; portanto detalhes por endpoint e percentis cobrem apenas essa janela. Totais diários, erros 4xx/5xx, média de latência, último acesso e popularidade por aplicação vêm do SQLite. Se não houver cobertura confiável para os últimos sete dias, o total de sete dias é `null`, não zero presumido.

Popularidade ignora health checks, URLs do próprio Sentinel e IPs não globais. O contador bruto continua incluindo esses requests. Em instalações internas com usuários em redes privadas, essa regra conservadora pode subestimar a popularidade; adapte a rede/identificação de clientes antes de usar o ranking para decisões de negócio. O IP usado é `$remote_addr` após a política `real_ip` do Nginx; Sentinel não confia cegamente em `X-Forwarded-For` do log.

`apps.yml` é opcional. Para excluir paths também dos contadores brutos e da janela de eventos, configure somente o bloco necessário:

```yaml
telemetry:
  ignored_path_prefixes:
    - /algum-path-interno/
applications: []
```

A exclusão é aplicada após o parsing e antes dos agregados. Alterações nesse arquivo requerem reinício do backend. A configuração não edita o log original.
