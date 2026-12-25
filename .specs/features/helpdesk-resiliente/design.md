# Helpdesk resiliente — Design

**Spec**: `spec.md` · **Status**: Implementado. O spike (T12) confirmou os tempos e as tentativas, sem necessidade do plano B da F2

Os valores de timeout, retry e concorrência foram confirmados pelo spike (T12) e pelos cenários de falha.

## 1. Arquitetura

```mermaid
graph LR
    C[Cliente] --> E[edge nginx :8000]
    E --> A[app FastAPI :8080]
    A -->|nomes lógicos + chave do gateway| G[gateway LiteLLM :4000]
    G --> P[provider-fake: openai / anthropic]
    G --> D[(db Postgres: chaves e gasto)]
```

## 2. Componentes de `app/helpdesk/` (versão final)

| Componente | Papel | Depende de | Previsão |
|---|---|---|---|
| `main` | Composição, leitura de ambiente, rotas, tradução de erros para HTTP | todos | I=1, D=0 |
| `schemas` | Tipos de valor e erros de domínio | — | zona de dor → **exceção declarada** |
| `ports` | Só `Protocol`s: `LLMGateway`, `TicketSource`, `JobStore` | `schemas` | A=1 |
| `classification`, `suggestion`, `extraction`, `report` | Features | `ports`, `schemas` | I≈0,67, D≈0,33 |
| `adapters.gateway` | **Único** que usa o SDK para falar com o gateway | `ports`, `schemas` | fora da zona |
| `adapters.tickets` | Leitura do JSONL | `ports` | I=0,5, fora da zona |
| `adapters.jobs` | Estado das tarefas em memória (só na `main`) | `ports`, `schemas` | fora da zona |

`config.py`, `llm.py` e `tickets.py` deixam de existir. Motivo: **todo módulo concreto folha (Ce=0, Ca≥1) cai na zona de dor**; reduzir o `Ca` de `config` para 1 não resolve, e ele é volátil, então não pode ser declarado estável. O ambiente é lido no ponto de composição e os valores são injetados.

Regras: erros vão em `schemas` (em `ports` diluiriam `A`); nenhum import serve só para mudar o número; os adapters usam SDK `openai` apontado para o gateway com `max_retries=0` na `main`; o SDK `anthropic` sai das dependências.

Ajuste na `v2-decoupled`: mesmas rotas e respostas síncronas, sem `adapters.jobs`.

### Oráculo da v1 (cálculo à mão, para validar o script)

| Componente | Ca | Ce | I | A | D |
|---|---|---|---|---|---|
| classification | 1 | 3 | 0,75 | 0 | 0,25 |
| config | 6 | 0 | 0 | 0 | 1 |
| extraction | 1 | 3 | 0,75 | 0 | 0,25 |
| llm | 4 | 1 | 0,2 | 0 | 0,8 |
| main | 0 | 5 | 1 | 0 | 0 |
| report | 1 | 4 | 0,8 | 0 | 0,2 |
| schemas | 5 | 0 | 0 | 0 | 1 |
| suggestion | 1 | 3 | 0,75 | 0 | 0,25 |
| tickets | 1 | 1 | 0,5 | 0 | 0,5 |

Na zona de dor hoje: `config`, `llm`, `schemas`.

## 3. Métrica (`metrics/measure.py`)

`python metrics/measure.py <caminho/helpdesk> --name <nome>` → `metrics/results/<nome>.csv` e `<nome>.svg`.

- `ast` da biblioteca padrão; CSV ordenado por componente, fim de linha `\n`, 2 casas.
- Resolver: `import helpdesk.x`, `from helpdesk import x`, `from . import x`, `from .x import Y`, `from ..ports import Y`. Importar um símbolo de um `__init__` não conta como componente.
- `A`: classes com base `Protocol` ou `ABC` (incluindo `typing.Protocol`, `abc.ABC`, `Protocol[T]`) / total de classes.
- Testes com uma árvore de exemplo e com o oráculo acima.

## 4. Gateway (`gateway/`)

Arquivos: `config.yaml`, `start.py` (sobe o proxy e cria as chaves de forma idempotente), `healthcheck.py` (saudável só com proxy no ar **e** chaves criadas).

### Capacidades e destinos

| Capacidade | Feature | Primário | Fallback técnico | Modelo fraco |
|---|---|---|---|---|
| `classificacao` | F1 | gpt-fake-large | claude-fake-large | gpt-fake-mini |
| `sugestao` | F2 | claude-fake-large | gpt-fake-large | gpt-fake-mini |
| `relatorio-temas` | F3 | claude-fake-large | gpt-fake-large | gpt-fake-mini |
| `extracao` | F4 | gpt-fake-large | claude-fake-large | **não há** |

- Cada destino é um **grupo próprio** (`classificacao`, `classificacao-fallback`, `classificacao-economico`). Repetir o `model_name` faria balanceamento, não fallback.
- `disable_cooldowns: true`: com cooldown o primário seria pulado e a evidência em `/admin/calls` ficaria inconsistente (e circuit breaker não é cobrado).
- Preços declarados (`input_cost_per_token`, `output_cost_per_token`), imagem fixada em `v1.102.1`, mapa de custos local (sem download externo).
- Na `v2-decoupled`: só os large primários, uma chave de aplicação, timeout folgado para não cortar os ~16 s da F2.

### Tentativas e orçamento de tempo (modo `main`)

Máximo de **2 tentativas por destino** (`num_retries: 1`, com backoff) para 429 e 5xx; **timeout não é repetido** (senão o orçamento estoura).

| Feature | Timeout por tentativa | Pior caso em `timeout` | Teto na aplicação | Limite exigido |
|---|---|---|---|---|
| F1 | 4 s | 3 × 4 = 12 s | 14 s → 503 | ≤15 s (normal ≤3 s) |
| F4 | 5 s | 2 × 5 = 10 s | 14 s → 503 | ≤15 s |
| F2 | 4 s até o primeiro trecho | 3 × 4 = 12 s | 13 s até o primeiro trecho → 503 | ≤15 s |
| F3 | 15 s por lote (normal ~10 s) | 3 × 15 = 45 s | 55 s sem nenhum lote concluído → `failed` | ≤60 s |

Máximo de chamadas por requisição: F1, F2 = 6; F4 = 4; F3 = 6 por lote.

### Governança

| Chave | Uso | Limite |
|---|---|---|
| `GATEWAY_API_KEY` | aplicação | orçamento mensal folgado (teto do ADR corporativo), sem rpm baixo (a F3 recusaria a si mesma) |
| `DEMO_BUDGET_KEY` | roteiro | `max_budget` mínimo |
| `DEMO_RPM_KEY` | roteiro | `rpm_limit: 2` |

O gasto é gravado com atraso: o roteiro faz a chamada, aguarda e então demonstra a recusa. Para repetir, zera o gasto via `/key/update`.

## 5. Compose

- `app`: **sem `env_file`**; recebe só `GATEWAY_URL` e `GATEWAY_API_KEY`; depende do `gateway` saudável.
- `gateway`: porta 4000 (roteiro), config montada como volume, chaves dos providers e master key.
- `db`: `postgres:16-alpine`, exigido para chaves virtuais e orçamento (ADR próprio). Sem serviço extra para criar chaves.
- `.env.example`: todas as variáveis novas com valores fictícios, para subir sem passo manual.
- `.gitattributes`: LF para `*.sh`, `gateway/**` e `metrics/results/*.csv`, sem renormalizar `app/`, `edge/`, `data/`, `provider-fake/`.

## 6. Fluxos da `main`

**F1 e F4 — síncrono.** Há alguém ou uma automação esperando agora, a saída é curta e não é consumível aos poucos.

**F2 — streaming SSE.** Alguém espera, ~16 s não cabe no orçamento, o texto é consumível aos poucos.
- `adapters.gateway` chama com `stream=True`; a rota **só envia o 200 após o primeiro trecho com texto**, ignorando trechos vazios ou só com `role` (o provider emite `message_start` antes de esperar o primeiro token); assim, falha antes do texto vira status de erro. O teto de 13 s cobre essa mesma espera e vale mesmo que o timeout do gateway não dispare.
- Cabeçalhos `X-Accel-Buffering: no` e `Cache-Control: no-cache` (a borda bufferiza por padrão e não pode ser alterada); nenhum middleware que acumule.
- Exceção ou fim sem `finish_reason` → `event: error`; sucesso → `event: end`.

**F3 — Asynchronous Request-Reply.** Ninguém olhando, painel sem callback, ~331 s em sequência.
- `POST` valida o período (422 mantido), cria a tarefa, responde `202` com `Location` **relativo** (a borda repassa `Host` sem a porta) e `Retry-After: 5`.
- Tarefa `asyncio` no mesmo processo (um worker do uvicorn), cliente assíncrono, leitura do arquivo fora do event loop, concorrência 8 (≈45 s no mês).
- Resultados unidos **na ordem dos lotes**, para manter a mesma saída da v1.
- Primeiro lote esgotado → cancela os demais e marca `failed` com motivo.
- `GET status` → 200 (`pending`/`running` com `progress` / `failed` com `reason`), 303 quando `done`, 404 se desconhecido.
- Sem fila nem worker externo: sobreviver a reinício não é cobrado.

## 7. Fallback com modelo fraco

| Feature | Decisão | Evidência | Sem nenhum large | Nenhum destino disponível |
|---|---|---|---|---|
| F1 | Aceitar | saída idêntica (0 diferenças) | 200, mesmo resultado | 503 explícito |
| F2 | Aceitar | texto mais curto; o atendente revisa | 200 em stream | 503 explícito |
| F3 | Aceitar | temas idênticos | 202 → `done` | `failed` com motivo |
| F4 | **Falhar** | pega a nota fiscal como pedido e perde o produto; automação sem revisão | 503 explícito | 503 explícito |

## 8. ADRs

| ADR | Nível | Tema |
|---|---|---|
| 0001 | corporativa | Providers aceitos e teto mensal de gasto com IA |
| 0002 | solução | LiteLLM como gateway e sua posição |
| 0003 | solução | Capacidades lógicas e modelos físicos |
| 0004 | solução | Modo de execução (seção por feature) |
| 0005 | solução | Fallback técnico e modelo fraco (seção por feature) |
| 0006 | solução | Chaves, orçamentos e limites; onde moram timeout e retry |
| 0007 | software | Postgres para o estado do gateway |
| 0008 | software | Leitura da métrica e exceção `schemas` |
| 0009 | software | Portas e adapter único do gateway; tarefa assíncrona em memória |

## 9. Riscos

| Risco | Impacto | Mitigação |
|---|---|---|
| LiteLLM fazer fallback no meio do stream e emendar outra resposta | FLX-03 falha, texto duplicado | T12 testa antes; plano B: sem fallback do gateway na F2 e fallback na aplicação só antes do primeiro trecho, documentado no ADR |
| Semântica do timeout em streaming cortar geração longa | F2 truncada | T12 testa com os ~16 s e com `slow` |
| Tentativas diferentes das declaradas (retry dentro do fallback) | GW-05 falha | T12 conta em `/admin/calls` |
| Buffer no caminho do SSE | FLX-02 falha | cabeçalhos, sem middleware, teste com carimbo de tempo por trecho |
| Primeira subida do gateway lenta (migração do banco) | `--wait` falha | `start_period` folgado no healthcheck |
| Fim de linha do Windows em scripts e CSV | container não sobe ou CSV "difere" | `.gitattributes`, script de start em Python |
| Parâmetros de chaves/roteamento diferentes na versão fixada | retrabalho | conferir no Context7 e contra o container |
