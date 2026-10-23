# Requests Nginx no Sentinel 2.0

Sentinel lê apenas logs JSON Lines com `log_format sentinel_json`. Veja [configuração de exemplo](../deploy/nginx-sentinel.conf.example). `$uri` evita gravar query strings. O campo `$host` associa a requisição ao domínio. O processo não pede root nem altera Nginx ou permissões.

Arquivos `access_log ... sentinel_json` descobertos nas configurações Nginx são lidos separadamente a cada `SENTINEL_NGINX_SAMPLE_INTERVAL_SECONDS` (padrão 15 s). Se a configuração não for legível, informe `SENTINEL_NGINX_ACCESS_LOG` no `.env`. Use grupo ou ACL de leitura para os arquivos e travessia dos diretórios; reaplique a ACL quando o Nginx rotacionar logs. Ausência, permissão negada, arquivo vazio e cobertura parcial têm estados distintos na API. O diagnóstico em `/api/diagnostics/collectors` mostra o último check.

Cada arquivo tem checkpoint SQLite com dispositivo, inode, offset e marcador de conteúdo. Sentinel retoma do checkpoint após reinício, lê o fim do arquivo rotacionado por renomeação quando ele ainda existe e detecta truncamento/copytruncate. Se parte do histórico desapareceu, `truncated` indica cobertura parcial. Checkpoint e agregados diários entram na mesma transação, evitando contar de novo após reinício. Não se guardam linhas HTTP completas no SQLite.

`GET /api/requests/overview`, timeseries, endpoints, erros e acessos recentes usam o snapshot de eventos em memória. A memória retém no máximo `SENTINEL_NGINX_MAX_EVENTS`; portanto detalhes por endpoint e percentis cobrem apenas essa janela. Totais diários, erros 4xx/5xx, média de latência, último acesso e popularidade por aplicação vêm do SQLite. Se não houver cobertura confiável para os últimos sete dias, o total de sete dias é `null`, não zero presumido.

Utilização relevante ignora health checks, URLs do próprio Sentinel, paths explicitamente ignorados e User-Agents de crawlers reconhecidos quando esse campo existe no log. O contador bruto continua incluindo esses requests. IP privado não é motivo para excluir uma chamada real de API. O formato JSONL padrão não inclui User-Agent, então não é possível reconhecer crawlers por esse sinal nessa instalação; se o operador optar por incluí-lo, o Sentinel o usa somente em memória. A classificação por User-Agent é heurística e pode ser falsificada.

Para habilitar esse sinal em um formato JSONL próprio, o operador pode acrescentar `"user_agent":"$http_user_agent"` ao `log_format` do Nginx. O Sentinel não modifica a configuração ativa. O log Nginx passa a conter esse campo individual; aplique a política local de acesso e retenção do log. O SQLite continua sem User-Agent individual.

Não existe identidade autenticada comum às aplicações. O alcance é uma **estimativa de endereços de cliente distintos**, nunca uma contagem comprovada de pessoas. Por padrão, fica indisponível. Para habilitá-lo, o operador deve verificar no Nginx ativo se `$remote_addr` representa o cliente esperado: em instalações atrás de proxy, conferir `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` e a cadeia de proxies confiáveis; sem proxy, confirmar o endereço de conexão diretamente. Depois dessa validação, definir `SENTINEL_REACH_CLIENT_IP_VERIFIED=true` no ambiente do Sentinel. `SENTINEL_TRUSTED_PROXY_IPS` protege requisições à própria API Sentinel e **não** valida os logs Nginx. O parser ignora `X-Forwarded-For` dos logs, inclusive em JSONL e combined. Veja a [documentação oficial do módulo realip](https://nginx.org/en/docs/http/ngx_http_realip_module.html).

O SQLite guarda apenas um esboço HyperLogLog de 1024 registradores por aplicação e dia local, protegido por HMAC com chave derivada do segredo já configurado do Sentinel. Não guarda endereços, User-Agents, hashes individuais ou requisições. Esboços diários são unidos por máximo de registradores para janelas de 1, 7 e 30 dias; as contagens distintas diárias nunca são somadas. O erro estatístico típico é cerca de 3,25%, além dos vieses de NAT, dispositivos compartilhados, múltiplos dispositivos e proxies. Se o segredo mudar, esboços antigos não são combinados com os novos e o alcance do período fica indisponível até haver cobertura íntegra. Esboços e observações de fonte são retidos por até 35 dias.

O ranking só compara a janela selecionada quando a fonte está ativa e pelo menos 95% dos intervalos de cinco minutos da janela têm observação, incluindo início e fim. Antes disso, aplicações entram em “Dados insuficientes”, inclusive as que já têm agregados antigos. O ranking padrão usa alcance quando há esboços completos e ao menos 95% das requisições relevantes têm endereço válido. Sem isso, usa requisições relevantes e informa o motivo; também permite ordenar por volume e dias ativos. Aplicações web e APIs com rotas são comparadas; workers e infraestrutura são separados. Requisições zero só entram em “Sem uso observado” quando a aplicação já foi vista no log e a correlação Nginx é forte. Mesmo 95% de verificações de legibilidade não provam que todos os eventos foram registrados; confira os diagnósticos após rotação ou falha da fonte antes de usar o ranking para decisões gerenciais.

`apps.yml` é opcional. Para excluir paths também dos contadores brutos e da janela de eventos, configure somente o bloco necessário:

```yaml
telemetry:
  ignored_path_prefixes:
    - /algum-path-interno/
applications: []
```

A exclusão é aplicada após o parsing e antes dos agregados. Alterações nesse arquivo requerem reinício do backend. A configuração não edita o log original.
