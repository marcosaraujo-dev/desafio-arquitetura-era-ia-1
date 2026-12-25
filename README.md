# Helpdesk com IA: da integração frágil à arquitetura resiliente

Entrega do desafio "Arquitetura na Era da IA". O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-1).

## Diagnóstico da v1

As quatro dores foram reproduzidas contra o `app/` do repositório base, pela borda (`localhost:8000`). Todos os comandos partem de:

```bash
cp .env.example .env && docker compose up -d --build --wait
J='Content-Type: application/json'
T='{"ticket_id":"TK-00042","text":"Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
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

**Causa:** `app/helpdesk/report.py:15-23` processa 34 lotes de 150 tickets em sequência (`llm.call_anthropic` em `report.py:18`) dentro da requisição HTTP (`main.py:28-30`). Desistir na borda não cancela o trabalho.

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

### Testes de caracterização

Com o ambiente no ar (Python 3.12 ou 3.11 no host):

```bash
pip install -r tests/requirements.txt            # uma vez
python -m pytest tests/characterization -q
```

A suíte exercita a aplicação pela borda e leva cerca de 1 minuto.
