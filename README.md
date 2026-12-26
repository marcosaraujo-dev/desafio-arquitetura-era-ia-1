# Helpdesk com IA: da integração frágil à arquitetura resiliente

Entrega do desafio "Arquitetura na Era da IA". O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-1).

## Visão geral

A aplicação (FastAPI) pede **capacidades lógicas** a um AI Gateway (LiteLLM), que decide provider e modelo, guarda as chaves e aplica orçamento, limite de requisições, retry, timeout e fallback. As features dependem de portas (`Protocol`); só um adapter conhece o SDK. Classificação (F1) e extração (F4) são síncronas, a sugestão de resposta (F2) chega em streaming SSE e o relatório de temas (F3) é Asynchronous Request-Reply.

**Quando um provider cai**, o gateway tenta o primário até duas vezes e usa o modelo equivalente do outro provider: o helpdesk continua respondendo. Sem nenhum modelo `large`, F1, F2 e F3 usam um `mini` e a F4 falha com 503, porque um campo errado gera uma troca errada. O único `mini` configurado é o da OpenAI (o `claude-fake-mini` existe no provider, mas não foi avaliado nem incluído): se a OpenAI inteira e o `large` da Anthropic caírem juntos, não há modelo fraco para assumir. Sem nenhum destino, as features síncronas respondem 503 e o relatório termina em `failed`, sempre antes de a borda desistir.

```
cliente → edge (:8000) → app → gateway (:4000) → provider-fake (openai / anthropic)
                                   └→ db (chaves e gasto)
```

## Diagnóstico da v1

As quatro dores foram reproduzidas contra o `app/` do repositório base, pela borda (`localhost:8000`). **Os comandos, os arquivos e os números de linha desta seção são os da tag `v1-coupled`**; na `main` esses arquivos não existem mais. Para reproduzir, pare o ambiente atual (`docker compose down`) e parta de um checkout da tag:

```bash
git worktree add ../v1 v1-coupled && cd ../v1
cp .env.example .env && docker compose up -d --build --wait
J='Content-Type: application/json'
T='{"ticket_id":"TK-00042","text":"Meu pedido #481516 n\u00e3o chegou e j\u00e1 passou do prazo, urgente"}'
curl -s -X POST localhost:8090/admin/reset
```

Padrões dos SDKs em uso (lidos no container: `openai._constants` e `anthropic._constants`): `openai 3.19.0` e `anthropic 1.8.0` usam **timeout de leitura de 600 s e 2 retries**. A borda desiste em 30 s (`edge/nginx.conf`, `proxy_read_timeout`).

### Dor 1: o relatório do mês não chega

```bash
curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' -X POST localhost:8000/reports/topics -H "$J" -d '{"start":"2026-08-01","end":"2026-08-31"}'
curl -s "localhost:8090/admin/calls?last=5000"
```

| Observado | Valor |
|---|---|
| Resposta | `504` em 30,06 s (página do nginx) |
| `/admin/calls` no instante do 504 | 4 chamadas `topics` |
| 60 s e 120 s depois | 10 e 16 chamadas: a aplicação continua gerando |
| Cerca de 5 min depois | 34 chamadas, 222.114 tokens de entrada e 12.162 de saída, sem ninguém para receber (~US$ 0,85 em `claude-fake-large`) |

**Causa:** `app/helpdesk/report.py:15-23` processa 34 lotes de 150 tickets em sequência (`llm.call_anthropic` em `report.py:18`) dentro da requisição HTTP (`main.py:30-32`). Desistir na borda não cancela o trabalho.

### Dor 2: a sugestão deixa o atendente esperando

```bash
curl -s -o /dev/null -w '%{http_code} total=%{time_total}s primeiro-byte=%{time_starttransfer}s\n' -X POST localhost:8000/tickets/reply-suggestion -H "$J" -d "$T"
```

Observado: `200`, primeiro byte em **15,99 s**, igual ao tempo total. Uma chamada `claude-fake-large / suggest` de 15,95 s em `/admin/calls`. A classificação e a extração respondem em ~1,1 s.

**Causa:** `app/helpdesk/suggestion.py:6` chama o modelo sem streaming e `llm.py:20-26` só devolve o texto completo.

### Dor 3: um provider fora do ar ou travado derruba parte do helpdesk

```bash
curl -s -X POST localhost:8090/admin/failures -H "$J" -d '{"provider":"openai","mode":"error_500"}'   # repetir com anthropic e com mode=timeout
```

Relatório testado com um único dia (`{"start":"2026-08-01","end":"2026-08-01"}`):

| Falha | F1 classificar | F4 extrair | F2 sugerir | F3 relatório (1 dia) | `/admin/calls` no provider afetado |
|---|---|---|---|---|---|
| openai `error_500` | **500** (1,4 s) | **500** (1,4 s) | 200 (16 s) | 200 (9,9 s) | 3 tentativas por requisição |
| openai `timeout` | **504** (30 s) | **504** (30 s) | 200 (16 s) | 200 (9,9 s) | 1 chamada pendurada cada |
| anthropic `error_500` | 200 (1,1 s) | 200 (1,1 s) | **500** (1,3 s) | **500** (1,3 s) | 3 tentativas por requisição |
| anthropic `timeout` | 200 (1,1 s) | 200 (1,1 s) | **504** (30 s) | **504** (30 s) | 1 chamada pendurada cada |

**Causa:** cada feature está presa a um provider (`classification.py:11`, `extraction.py:12`, `suggestion.py:6`, `report.py:18`), sem fallback. Os clientes em `llm.py:8-9` não definem timeout nem retry: valem 600 s e 2 retries.

### Dor 4: trocar o modelo exige mudar código e reconstruir

```bash
sed -i 's/CLASSIFICATION_MODEL = "gpt-fake-large"/CLASSIFICATION_MODEL = "gpt-fake-mini"/' app/helpdesk/config.py
docker compose restart app                        # não basta
docker compose up -d --build --wait app           # só agora muda
git checkout -- app                               # desfeito antes da tag
```

| Passo | Modelo registrado em `/admin/calls` |
|---|---|
| Antes | `gpt-fake-large` |
| Código alterado + `restart` | `gpt-fake-large` (o código está dentro da imagem) |
| Código alterado + `--build` | `gpt-fake-mini` |

**Causa:** nomes físicos de modelo fixos em `app/helpdesk/config.py:10-13`; a URL e a chave de cada provider também estão no código (`config.py:3-7`).

## Como rodar

```bash
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

A primeira subida leva alguns minutos (imagem e migração do banco do gateway).

### Testes

Com o ambiente no ar (Python 3.11 ou mais novo no host):

```bash
pip install -r tests/requirements.txt          # uma vez
python -m pytest tests/characterization -q     # resultados idênticos aos da v1
python -m pytest tests/contract -q             # modos de execução e cenários de falha (~5 min)
python -m pytest tests/metrics -q              # régua do script de métrica (usa a tag v1-coupled)
```

Os testes de contrato usam os endpoints `/admin` do provider e reiniciam os modos de falha.

**Atraso na porta 8000 nesta máquina de desenvolvimento.** Do host, o primeiro trecho da F2 por `localhost:8000` chegava em 1,85 s. Chegava em 0,84 s pela mesma borda publicada em outra porta, em 0,82 s dentro da rede do compose e em 0,83 s de um contêiner pela mesma porta publicada (`host.docker.internal:8000`). O atraso está, portanto, no host e não na aplicação. A causa é o antivírus (Kaspersky), que inspeciona o HTTP do host: com ele desligado, o primeiro trecho pela mesma `localhost:8000` chega em 0,82 a 1,00 s e os testes da F2 passam; religado, volta a ~1,85 s. Se `test_primeiro_texto_em_ate_1_5s` falhar só por isso, compare com uma segunda borda e aponte a suíte para ela:

```bash
# a rede é lida do próprio compose, qualquer que seja o nome da pasta
REDE=$(docker inspect "$(docker compose ps -q edge)" -f '{{range $nome, $_ := .NetworkSettings.Networks}}{{$nome}}{{end}}')
# MSYS_NO_PATHCONV impede o Git Bash (Windows) de converter o caminho do volume; no Linux e no macOS não tem efeito
MSYS_NO_PATHCONV=1 docker run -d --rm --name edge-teste --network "$REDE" -p 18765:80 \
  -v "$PWD/edge/nginx.conf:/etc/nginx/conf.d/default.conf:ro" nginx:1.27-alpine
HELPDESK_URL=http://127.0.0.1:18765 python -m pytest tests/contract -q
docker stop edge-teste
```

### Métrica

```bash
python metrics/measure.py app/helpdesk --name main

# para medir uma tag com o script desta branch
git worktree add ../v1-metrica v1-coupled
python metrics/measure.py ../v1-metrica/app/helpdesk --name v1-coupled
git worktree remove ../v1-metrica
```

## Métrica

Régua do requisito 3. Zona de dor: A < 0,5, I < 0,5 e D ≥ 0,5.

| Versão | Gráfico | Na zona de dor |
|---|---|---|
| v1-coupled | [v1-coupled.svg](metrics/results/v1-coupled.svg) | `config`, `llm`, `schemas` |
| v2-decoupled | [v2-decoupled.svg](metrics/results/v2-decoupled.svg) | `schemas` |
| main | [main.svg](metrics/results/main.svg) | `schemas` (exceção declarada) |

- **O que saiu da v1:** `llm` (I=0,20, D=0,80), do qual quatro features dependiam, foi substituído pela porta `ports.LLMGateway` (A=1) e pelo adapter. `config` (D=1,00) deixou de existir: modelos, chaves e URLs foram para o gateway, e o ambiente é lido em `main.py`. `tickets` virou `adapters.tickets`, atrás de uma porta.
- **O que o piloto ensinou:** reduzir o número de dependentes não tira um módulo folha concreto da zona; ele precisa deixar de existir ([plano](docs/refactoring-plan.md)).
- **Na main:** o gateway passou a `adapters.gateway` (I=0,67), surgiu `adapters.jobs` e `ports` segue com A=1 (D=0,12).
- **Exceção:** `schemas`, tipos de valor do domínio, estável por natureza ([ADR 0008](docs/adr/0008-leitura-da-metrica.md)).

**Componente que chama o gateway:** `adapters.gateway` (`app/helpdesk/adapters/gateway.py`). Só `main.py` o importa.

## Tabela de capacidades

| Capacidade | Feature | Primário | Fallback técnico | Modelo fraco | Máx. de tentativas por destino |
|---|---|---|---|---|---|
| `classificacao` | F1 | gpt-fake-large | claude-fake-large | gpt-fake-mini | 2 |
| `sugestao` | F2 | claude-fake-large | gpt-fake-large | gpt-fake-mini | 2 |
| `relatorio-temas` | F3 (por lote) | claude-fake-large | gpt-fake-large | gpt-fake-mini | 2 |
| `extracao` | F4 | gpt-fake-large | claude-fake-large | nenhum | 2 |

A segunda tentativa vale para 429 e 5xx, com backoff. **Timeout não é repetido** (1 tentativa). Timeout por tentativa: F1 4 s, F2 4 s por trecho, F3 15 s, F4 5 s.

## Tabela de fallback

| Feature | Sem nenhum modelo large | Sem nenhum destino |
|---|---|---|
| F1 classificar | 200, pelo mini (mesmo resultado) | 503 `{"detail": "Modelo indisponível no momento"}` |
| F2 sugerir resposta | 200 em stream, texto mais curto, pelo mini | 503, antes de abrir o stream |
| F3 relatório | 202 e depois `done`, pelo mini | 202 e depois `failed` com `reason` |
| F4 extrair | **503**, sem chamar mini | 503 |

"Sem nenhum modelo large" pressupõe o `mini` disponível. Como o único configurado é o `gpt-fake-mini`, com a OpenAI inteira fora e o `claude-fake-large` fora, F1 e F2 respondem 503 e o relatório termina em `failed`.

## Fluxos

Nos corpos abaixo, `\u00e3` e `\u00e1` são escapes JSON de "ã" e "á": assim os comandos funcionam também no Git Bash do Windows, que corrompe acentos digitados em `curl -d`.

### F1 classificar (síncrono)

```bash
curl -s -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" \
  -d '{"ticket_id":"TK-00042","text":"Meu pedido #481516 n\u00e3o chegou e j\u00e1 passou do prazo, urgente"}'
```

### F2 sugerir resposta (streaming SSE)

```bash
curl -N -X POST localhost:8000/tickets/reply-suggestion -H "Content-Type: application/json" \
  -d '{"ticket_id":"TK-00042","text":"Meu pedido #481516 n\u00e3o chegou e j\u00e1 passou do prazo, urgente"}'
```

Trechos em `data: {"chunk": "..."}`; fim em `event: end`; falha no meio em `event: error` com `{"ticket_id", "message": "A geração foi interrompida"}`.

### F3 relatório de temas (Asynchronous Request-Reply)

```bash
curl -i -X POST localhost:8000/reports/topics -H "Content-Type: application/json" \
  -d '{"start":"2026-08-01","end":"2026-08-31"}'
# 202 Accepted, Location: /reports/topics/status/<id>, Retry-After: 5

curl -i localhost:8000/reports/topics/status/<id>   # 200 {"state":"running","progress":"1800/5000"} até 303
curl -s localhost:8000/reports/topics/<id>          # relatório completo
```

`state` pode ser `pending`, `running` ou `failed` (com `reason`). Identificador desconhecido, ou resultado ainda não pronto, responde 404. O estado fica em memória: reiniciar o `app` perde os pedidos.

### F4 extrair dados do pedido (síncrono)

```bash
curl -s -X POST localhost:8000/tickets/extraction -H "Content-Type: application/json" \
  -d '{"ticket_id":"TK-00042","text":"Meu pedido #481516 n\u00e3o chegou e j\u00e1 passou do prazo, urgente"}'
```

## Troca de modelo

Arquivo: `gateway/config.yaml`. No grupo da capacidade, altere `model` e **os preços** (`input_cost_per_token`, `output_cost_per_token`); ao mudar de provider, altere também `api_base` e `api_key`. Exemplo, classificação no modelo mini:

```yaml
  - model_name: classificacao
    litellm_params:
      model: openai/gpt-fake-mini
      api_base: http://provider-fake:8090/openai/v1
      api_key: os.environ/FAKE_OPENAI_KEY
      timeout: 4
      max_retries: 0
      input_cost_per_token: 0.00000015
      output_cost_per_token: 0.0000006
```

```bash
docker compose restart gateway && docker compose up -d --wait gateway
curl -s -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id":"TK-1","text":"Meu pedido atrasou"}'
curl -s "localhost:8090/admin/calls?last=1"    # "model": "gpt-fake-mini"
```

O `app` não é reconstruído nem reiniciado.

## Roteiro de governança

As chaves de demonstração são criadas na subida. O gasto e a contagem são zerados com `docker compose restart gateway && docker compose up -d --wait gateway`.

```bash
BODY='{"model":"classificacao","messages":[{"role":"user","content":"TASK: classify\nPedido atrasado"}]}'
pedir() { curl -s -w ' [%{http_code}]\n' localhost:4000/v1/chat/completions -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "$BODY"; }

# Orçamento: a primeira passa e consome; a segunda é recusada (429 "Budget has been exceeded").
curl -s -X POST localhost:8090/admin/reset
pedir sk-demo-orcamento-0001
pedir sk-demo-orcamento-0001
curl -s localhost:8090/admin/calls          # só 1 chamada

# Limite de 2 requisições por minuto: a terceira é recusada (429 "Rate limit exceeded").
curl -s -X POST localhost:8090/admin/reset
pedir sk-demo-limite-0001
pedir sk-demo-limite-0001
pedir sk-demo-limite-0001
curl -s localhost:8090/admin/calls          # só 2 chamadas
```

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-providers-aceitos-e-teto-de-gasto.md) | corporativa | OpenAI e Anthropic; teto de US$ 50 por 30 dias |
| [0002](docs/adr/0002-litellm-como-gateway.md) | solução | LiteLLM entre a aplicação e os providers |
| [0003](docs/adr/0003-capacidades-logicas.md) | solução | Uma capacidade lógica por feature |
| [0004](docs/adr/0004-modo-de-execucao.md) | solução | Síncrono (F1, F4), SSE (F2), assíncrono (F3) |
| [0005](docs/adr/0005-fallback.md) | solução | Fallback técnico em todas; mini em F1 a F3, não em F4 |
| [0006](docs/adr/0006-governanca-e-local-da-resiliencia.md) | solução | Chaves, limites, retry e fallback no gateway |
| [0007](docs/adr/0007-postgres-para-o-gateway.md) | software | Postgres para chaves e gasto |
| [0008](docs/adr/0008-leitura-da-metrica.md) | software | `schemas` como única exceção da métrica |
| [0009](docs/adr/0009-portas-adapter-unico-e-tarefa-em-memoria.md) | software | Portas, adapter único e tarefas em memória |
