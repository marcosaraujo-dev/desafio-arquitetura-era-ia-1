# Helpdesk resiliente — Plano de tarefas

## Protocolo de execução (obrigatório)

Executar com a skill `tlc-spec-driven` (fluxo Execute): uma tarefa por vez, gate verde, um commit atômico em português por tarefa, e verificador independente ao final. Se a skill não puder ser ativada, parar e avisar. Nenhum `git push` sem autorização explícita.

**Design**: `design.md` · **Status**: T1 a T24 concluídas (ver `validation.md`); T25 aguarda autorização

## Matriz de cobertura de testes

Diretrizes: enunciado e padrões do harness. O repositório base não tem testes da aplicação.

| Camada | Teste | Expectativa | Local | Comando |
|---|---|---|---|---|
| Script de métrica | unit | todas as formas de import, `A`, oráculo da v1 | `tests/metrics/` | `python -m pytest tests/metrics -q` |
| Comportamento da v1 | caracterização (pela borda) | corpo exato das 4 features + erros de entrada | `tests/characterization/` | `python -m pytest tests/characterization -q` |
| Contrato novo e cenários de falha | integração (pela borda + `/admin`) | 1:1 com FLX e GW, todos os casos de borda | `tests/contract/` | `python -m pytest tests/contract -q` |
| Config, compose, documentação | nenhum | gate de build | — | gate de build |

## Gates

| Nível | Quando | Comando |
|---|---|---|
| Rápido | métrica | `python -m pytest tests/metrics -q` |
| Completo | código de `app/` ou gateway | `docker compose up -d --build --wait` + suíte aplicável |
| Build | fim de fase | subida limpa (`down -v` e `up --wait`) + todas as suítes aplicáveis + greps GW-01/02 + `git diff --stat upstream/main -- provider-fake edge data` vazio |

Até a `v2-decoupled` a suíte aplicável é a de caracterização **sem alteração**.

## Fases e tarefas

### Fase 1 — Diagnóstico e rede de segurança (marco `v1-coupled`)

| ID | Entrega | Depende | Requisitos | Pronto quando | Testes / gate |
|---|---|---|---|---|---|
| T1 | `git fetch upstream` (base `a1aedd7` se o conteúdo conferir) + README: "Diagnóstico da v1" (4 dores) | — | DIAG-01, RST-01 | Comandos executados pela borda; status, tempos, `/admin/calls` e `arquivo:linha` registrados; 504 do mês e chamadas continuando depois dele observados; timeout/retry padrão dos SDKs citado com fonte; alteração temporária da troca de modelo desfeita | nenhum / build |
| T2 | `tests/characterization/` + `tests/requirements.txt` | T1 | CHAR-01 | F1 (3 casos), F2 (texto integral), F3 (2026-08-01 a 02: 2 lotes, ~20 s; e período vazio), F4 (incluindo TK-00002, um com produto, um sem pedido), erros 422 por feature; sem asserts sobre provider/modelo/falha; comando da suíte documentado no README; verde na v1 | caracterização / completo |
| T3 | Tag `v1-coupled` | T2 | DIAG-02 | `git diff upstream/main v1-coupled -- app/` vazio; suíte verde | caracterização / build |

### Fase 2 — Medir e planejar

| ID | Entrega | Depende | Requisitos | Pronto quando | Testes / gate |
|---|---|---|---|---|---|
| T4 | `metrics/measure.py` + testes + `.gitattributes` | T3 | MET-01, MET-04 | Testes verdes; bate com o oráculo do design | unit / rápido |
| T5 | `metrics/results/v1-coupled.{csv,svg}` | T4 | MET-02, MET-03 | Medido sobre `git worktree add` da tag; reexecução reproduz | nenhum / rápido |
| T6 | `docs/refactoring-plan.md` (inicial) | T5 | REF-01 | Componentes-alvo, estratégia de cada um, critério de pronto pela métrica | nenhum / build |

### Fase 3 — Gateway, piloto e desacoplamento (marco `v2-decoupled`)

| ID | Entrega | Depende | Requisitos | Pronto quando | Testes / gate |
|---|---|---|---|---|---|
| T7 | `gateway/` mínimo + `db` + `gateway` no compose + `.env.example` | T6 | REF-02, RST-03 | 4 capacidades no primário; chave de aplicação criada sem passo manual; `up --wait` verde do zero | caracterização / completo |
| T8 | Piloto: inverter a dependência de `classification` (`ports`, `adapters.gateway`) | T7 | REF-01, REF-02 | Suíte inalterada verde; `/admin/calls` mostra a chamada vinda do gateway; medição antes/depois no plano | caracterização / completo |
| T9 | Revisão do plano | T8 | REF-01 | Ao menos uma mudança justificada **pelo que o piloto ou a medição realmente mostrou** | nenhum / build |
| T10 | Escalar: demais features, `adapters.tickets`, remover `config`/`llm`/`tickets`, compose sem chaves na app; registrar o handoff ao agente | T9 | REF-02, GW-01, GW-02, RST-02 | Suíte inalterada verde; greps vazios; `exec app env` sem chaves; handoff no plano (o que foi entregue, como testes e métrica aceitaram/rejeitaram) | caracterização / completo |
| T11 | `v2-decoupled.{csv,svg}` + tag `v2-decoupled` | T10 | MET-02, CHAR-02, CHAR-03, REF-02 | Suíte verde nas duas tags; diff da suíte vazio | caracterização / build |

### Fase 4 — Resiliência e governança

| ID | Entrega | Depende | Requisitos | Pronto quando | Testes / gate |
|---|---|---|---|---|---|
| T12 | **Spike LiteLLM (gate de T13 e T17)**: erro no meio do stream, timeout em stream (incluindo `claude-fake-large` em `slow`), contagem de tentativas, backoff, atraso do orçamento; script de evidência mini × large (HTTP direto no provider) | T11 | GW-05, GW-07, FLX-03 | Cada resposta registrada com `/admin/calls`; saída do script salva antes de habilitar modelos fracos; design atualizado; plano B decidido se necessário | nenhum / build |
| T13 | Retry, timeout, fallback técnico e modelo fraco; `max_retries=0` e teto de tempo na app | T12 | GW-05, GW-06, GW-07, FLX-07 | Cenários de `error_500`, `error_429`, `timeout` e dois large fora passam; contagens conferem | contrato / completo |
| T14 | Chaves de demonstração, preços, orçamento e rpm | T13 | GW-04 | Recusas sem aumento em `/admin/calls`; roteiro repetível | contrato / completo |
| T15 | Verificar troca de modelo reiniciando só o gateway | T14 | GW-03 | `restart gateway` seguido de `docker compose up -d --wait gateway`; preço declarado alterado junto com o modelo; novo modelo em `/admin/calls`; `StartedAt` do app inalterado ao fim; config revertida | contrato / completo |

### Fase 5 — Modos de execução (marco `main`)

| ID | Entrega | Depende | Requisitos | Pronto quando | Testes / gate |
|---|---|---|---|---|---|
| T16 | F1 e F4 síncronos com teto explícito | T15 | FLX-01, FLX-07, FLX-08 | F1 ≤3 s; primário em `timeout` ≤15 s; F4 503 sem large | contrato / completo |
| T17 | F2 em SSE | T16 | FLX-02, FLX-03, FLX-07 | Primeiro trecho **com texto** ≤1,5 s pela borda; `event: error` no `midstream_error`; falha antes do texto vira status HTTP; testes da F2 na suíte de caracterização da `main` atualizados | contrato / completo |
| T18 | F3 assíncrona (`adapters.jobs`) | T17 | FLX-04, FLX-05, FLX-06, FLX-08 | 202 ≤1 s; mês com 5.000; `failed` ≤60 s em `error_500` e em `timeout`; após `failed`, `/admin/calls` para de crescer; testes da F3 na suíte atualizados | contrato / completo |
| T19 | `main.{csv,svg}` | T18 | MET-02, MET-05, MET-06 | Só `schemas` na zona de dor; gateway importado só por `main` | unit / build |

### Fase 6 — Decisões, README e verificação

| ID | Entrega | Depende | Requisitos | Pronto quando | Testes / gate |
|---|---|---|---|---|---|
| T20 | ADRs 0001–0003 | T19 | DEC-01, DEC-02, DEC-03 | Contexto, opções, decisão, consequências, evidência e `Nível:` | nenhum / build |
| T21 | ADRs 0004–0006 (citando a evidência do T12) | T20 | DEC-03, DEC-04 | Seção por feature com contrato e pergunta da árvore | nenhum / build |
| T22 | ADRs 0007–0009 | T21 | DEC-05, MET-05 | Todo serviço extra e exceção justificados | nenhum / build |
| T23 | README completo | T22 | DOC-01, MET-06 | 10 seções; cada comando executado como escrito | nenhum / build |
| T24 | Verificação do zero em clone limpo | T23 | DOC-02 e todos | Todos os IDs da spec com evidência em `validation.md`, seguindo só o README | todas / build |
| T25 | Publicar `main` e tags (**com autorização**) | T24 | DIAG-02 | `git push origin main --tags`; fork público conferido | nenhum / — |

## Mapa de execução

```
F1: T1→T2→T3  →  F2: T4→T5→T6  →  F3: T7→T8→T9→T10→T11
→  F4: T12→T13→T14→T15  →  F5: T16→T17→T18→T19  →  F6: T20→T21→T22→T23→T24→T25
```

## Validações do plano

**Granularidade** — cada tarefa tem um entregável. T10 (escala do desacoplamento) e T23 (README) são as maiores; são coesas porque um estado intermediário não seria demonstrável. ✅

**Diagrama × dependências** — a cadeia é linear; cada "Depende" aponta para a tarefa anterior, igual ao mapa. ✅

**Co-localização de testes** — script de métrica com unit na própria T4; código de `app/` e gateway com caracterização ou contrato na própria tarefa; documentação sem teste. ✅

## Checklist final de entrega

- [ ] Fork público; tags `v1-coupled` e `v2-decoupled` publicadas
- [ ] `provider-fake/`, `edge/`, `data/` intactos
- [ ] `metrics/results/` com 3 CSVs e 3 gráficos
- [ ] `docs/refactoring-plan.md` e `docs/adr/` completos
- [ ] README com as 10 seções
- [ ] Clone limpo sobe com um comando e `/health` responde 200
- [ ] Todos os IDs de `spec.md` com evidência

## Ferramentas por fase

Context7 (LiteLLM, FastAPI, SDK OpenAI) antes de codificar; skill `grounding-check` por tarefa; `create-adr` na fase 6. Subagentes só com sua autorização; o verificador final roda como passe independente.
