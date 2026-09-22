# Requests: exclusão de tráfego e exploração das tabelas

O Nginx continua registrando todos os acessos no JSONL. Para impedir que o
polling do próprio Sentinel domine a telemetria, configure no `apps.yml`:

```yaml
telemetry:
  ignored_path_prefixes:
    - /sentinel/
    - /sentinel-api/

applications:
  # Preserve as aplicações e regras existentes.
```

O código é genérico: outros paths, como `/health/`, podem ser configurados da
mesma forma. A comparação é sensível a maiúsculas/minúsculas e respeita limites
de segmentos: `/sentinel/` também cobre `/sentinel`, mas não `/sentinel-other`;
`/sentinel-api/` não cobre `/sentinel-api-v2`. Query strings não participam da
comparação. Sem configuração, nenhum path é excluído. Um prefixo `/` exclui
todos os paths. Entradas inválidas são ignoradas com aviso de configuração.

A exclusão ocorre depois do parsing e antes do matching de aplicações e da
inserção no deque. Por isso eventos excluídos não chegam ao overview, volumes,
taxas, latência/percentis, IPs únicos, Top sistemas, endpoints, erros, recent,
timeseries ou estatísticas HTTP de Applications. O longest-prefix matching
existente é preservado. Tráfego realmente desconhecido continua como
“Não identificado”. O arquivo bruto não é alterado.

A configuração é carregada somente no startup. Reiniciar a API cria um cache
novo; leitura inicial, append, truncamento e rotação aplicam a mesma regra.
O limite atual da janela de leitura do log permanece: a exclusão não implica
reprocessar todo o histórico. A cobertura e o indicador `truncated` continuam
representando a janela efetivamente disponível.

## Endpoints e Top erros

As duas tabelas processam os dados recebidos nesta ordem: filtros, busca,
ordenação e paginação. O polling existente continua e não é reiniciado pelos
controles locais. Cada lista solicita até 500 grupos, dentro do limite já
suportado pela API; as contagens indicam somente registros carregados. A
interface reaproveita cobertura/eventos em memória e indica cobertura parcial
ou limite da lista atingido, sem prometer histórico completo.

- **Endpoints:** busca por sistema, método ou endpoint; filtros por sistema,
  método, com/sem erro, 4xx, 5xx e faixas de P95. As faixas são `<50`, `[50,100)`,
  `[100,300)`, `[300,500)`, `[500,1000]` e `>1000` ms. Todas as 11 colunas são
  ordenáveis: Sistema, Método, Endpoint, Requests, Média, P90, P95, P99, 4xx,
  5xx e Erro %. A ordem inicial é Requests decrescente.
- **Top erros:** busca por sistema, método, endpoint ou status; filtros por
  sistema, método, 4xx, 5xx ou código presente nos dados. As sete colunas são
  ordenáveis: Status, Sistema, Método, Endpoint, Quantidade, Última ocorrência
  e Latência média. A ordem inicial é Quantidade decrescente.

Sistemas e métodos vêm dos dados. Números são ordenados numericamente e a
última ocorrência usa o instante do timestamp, incluindo timezone. Filtros
ativos têm contagem e botão de limpeza. Os estados vazios distinguem falta de
telemetria, ausência de registros e filtros sem resultado.

As páginas têm 25, 50 ou 100 itens (padrão 25). Filtro, ordenação ou tamanho da
página voltam à página 1. Novas coletas preservam controles e página; caso a
lista encolha, a página é ajustada para a última válida. As tabelas têm scroll
horizontal, altura máxima de 560 px, cabeçalhos sticky com `aria-sort` e ícones
de ordenação. A paginação fica fora do scroll. Paths longos usam ellipsis e
`title` com o conteúdo completo.

## Ativação manual no servidor

O `apps.yml` real não é modificado pelo código nem por esta alteração. Adicione
manualmente a seção `telemetry` acima ao arquivo existente e, após o deploy:

```sh
pm2 restart sentinel-api
```

## Validação focada

```sh
# Na pasta backend
python -m unittest tests.test_requests_ignored_paths -v

# Na pasta frontend, com Node 22.18+ (sem biblioteca de testes adicional)
node --experimental-strip-types --test tests/request-analytics.test.mjs
npm run typecheck
npm exec -- vite build
```
