# Validação — helpdesk resiliente

**Veredito: PASS com uma ressalva** (FLX-02 pela porta 8000 nesta máquina).
Verificação feita pelo próprio autor em clone limpo, sem verificador independente (sem subagentes).

## Gate em clone limpo

- `cp .env.example .env && docker compose up -d --build --wait`: saudável em 42 s (imagens em cache), `/health` 200.
- `python -m pytest tests -q`: **48 passaram, 1 falhou** (`test_primeiro_texto_em_ate_1_5s…`: 1,84 s).

## Ressalva: FLX-02

| Caminho | Primeiro trecho |
|---|---|
| dentro da rede do compose, pela borda | 0,82 s |
| mesma borda publicada em outra porta do host | 0,84 s |
| `localhost:8000` | 1,84 a 1,91 s |

Um contêiner acessando a mesma porta publicada (`host.docker.internal:8000`) recebeu em 0,83 s. Há Kaspersky na máquina; atribuir o atraso à inspeção HTTP dele é inferência, não foi confirmado desligando-o.
Com `HELPDESK_URL` na outra porta, os testes de F2 passaram (23 de 23, com a caracterização).

## Tags, cada uma em checkout próprio

| Tag | `up --wait` | Caracterização | Observação |
|---|---|---|---|
| `v1-coupled` (32e8356) | ok | 17 de 17 | |
| `v2-decoupled` (6d7cc9e) | ok | 17 de 17 | greps vazios, `exec app env` sem chaves |

## Cenários extras

- `docker compose kill gateway` durante um stream da F2: `event: error`; com o gateway fora, F1 responde 503 em 4,0 s.
- `/key/info` da chave da aplicação: `max_budget` 50, `budget_duration` 30d.

## Evidência por requisito

| Requisitos | Evidência |
|---|---|
| DIAG-01 | README, "Diagnóstico da v1" |
| DIAG-02 | `git diff upstream/main v1-coupled -- app` vazio |
| CHAR-01..03 | `tests/characterization/`; verde na v1 e na v2; diff entre tags vazio |
| MET-01..04 | `tests/metrics/` (inclui o oráculo da v1); CSV da v1 reproduzido sobre checkout da tag |
| MET-05, MET-06 | `metrics/results/main.csv`; SDK só em `adapters/gateway.py`, importado só por `main.py` |
| REF-01, REF-02 | `docs/refactoring-plan.md`; suíte sem alteração na v2 |
| GW-01, GW-02 | greps vazios; `exec app env` sem chaves |
| GW-03 | `gpt-fake-mini` em `/admin/calls`; `StartedAt` do app inalterado |
| GW-04 | roteiro executado duas vezes: 1 e 2 chamadas, recusas sem chamada nova |
| GW-05..07 | `tests/contract/` (sequência de modelos por cenário) |
| FLX-01, 03..08 | `tests/contract/`; tudo em 429: F1 503 em 14,0 s, F4 em 9,8 s, F2 em 13,0 s |
| DEC-01..05 | `docs/adr/` 0001 a 0009 (1 corporativa, 5 solução, 3 software) |
| DOC-01, DOC-02 | README com as 10 seções; clone limpo |
| RST-01..03 | `git diff upstream/main -- provider-fake edge data` vazio; Python 3.12 + FastAPI; sem serviço externo |

## Sensor de discriminação

| Defeito injetado | Detectado |
|---|---|
| erro no meio do stream vira `event: end` | sim |
| SDK volta a repetir chamadas | sim |
| lote com falha não marca `failed` | sim |

## Fork público (T25)

Publicado com autorização. Clone novo do GitHub, com fim de linha LF: `up --wait` ok, `/health` 200, **48 de 49** (a mesma falha de FLX-02), diretórios protegidos e diffs das tags conforme exigido, greps vazios, CSV da v1 reproduzido.

## Pendências

- Confirmar a causa do atraso na porta 8000 (pausar a proteção web do antivírus ou medir em outra máquina).

## Verificação independente (2026-12-26)

Um agente verificador, sem participação na implementação, refez os critérios de aceite num clone novo do GitHub: 31 de 32 passaram e o critério 27 (ADR de fallback) passou parcialmente. Achados e correções:

| Achado | Correção |
|---|---|
| F2 respondia 503, sem tentar o mini, com o primário fora e o `large` do fallback em `slow` | Entrada `sugestao-fallback` em `fallbacks` e teste de contrato (falha sem a correção, passa com ela). Matriz de 25 combinações de modos na F2: no máximo 5 chamadas e 12,2 s de tempo total. Com os três destinos fora: no máximo 2 chamadas por modelo (6 ao todo) e 503 em até 13 s |
| Causa do atraso na porta 8000 descrita como não confirmada | Confirmada alternando o antivírus; README e ADR 0004 atualizados |
| Reescrita da justificativa do adapter sem registro | Nota no plano de refatoração |
| Dependência da OpenAI no modo sem `large`; worktree repetido; comando da borda de teste | README e ADR 0005 |

Suíte após as correções, com o antivírus ligado: 49 de 50; a falha é o primeiro trecho pela porta 8000 (1,86 s). Os 8 testes da F2 passam por uma segunda borda na porta 18765.
