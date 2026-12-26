# Helpdesk resiliente — Especificação

Fonte da verdade: `desafio/desafio.md`. Em caso de divergência entre este documento e o enunciado, **o enunciado vence**.

## Problema

O helpdesk chama OpenAI e Anthropic direto do código, de forma síncrona, sem timeout nem política de retry. Quatro dores: o relatório mensal morre no proxy (504), a sugestão deixa o atendente ~16 s sem ver nada, a queda de um provider para metade do sistema, e trocar de modelo exige deploy.

## Fatos medidos no reconhecimento

Calculados sobre `provider-fake/app/tasks.py` e `data/tickets.jsonl`. São insumo de projeto; a evidência entregue nos ADRs deve ser reobservada por HTTP no provider.

| Fato | Valor |
|---|---|
| F1 classify (large) | ~1,2 s |
| F2 suggest large / mini | ~601 tokens, ~16 s / ~267 tokens, ~2 s |
| F3 mês inteiro | 34 lotes, ~331 s em sequência, lote mais lento ~10 s, maior lote 6.729 tokens (contexto 8.000), ~US$ 0,85 (claude large) |
| Mini × large: classify | 0 diferenças em 5.000 tickets |
| Mini × large: extract | 717 `order_number` e 953 `product` diferentes em 5.000 |
| Mini × large: topics | o tamanho do modelo é ignorado (saída idêntica) |
| Mini × large: suggest | texto mais curto (~1.000 contra ~2.400 caracteres) |

## Objetivos

- [ ] Fork público com tags `v1-coupled` e `v2-decoupled` e a `main` final
- [ ] Diagnóstico, ADRs, plano de refatoração e medições versionados
- [ ] Trocar modelo, derrubar provider e estourar orçamento se comportam como os ADRs dizem

## Fora de escopo

| Item | Motivo |
|---|---|
| Cache, RAG, observabilidade além de logs, evals, segurança de prompt | Enunciado |
| Autenticação de usuários, frontend, deploy em nuvem | Enunciado |
| Persistir tarefas assíncronas após reinício | Enunciado |
| Cancelar geração quando o cliente fecha o stream | Enunciado |
| Batch API, deduplicação de relatório, circuit breaker | Enunciado |

## Premissas e decisões assumidas

| Premissa | Padrão adotado | Motivo | Confirmado? |
|---|---|---|---|
| Padrões globais (envelope Result Pattern, log em `.txt`, auditoria, notificações) | Não aplicar | O contrato do desafio fixa os corpos das respostas e penaliza escopo extra | sim (plano aprovado) |
| Gateway | LiteLLM Proxy `v1.102.1` | Sugerido pelo enunciado e testado pelo provider-fake | sim (plano aprovado) |
| Medição | Script Python só com biblioteca padrão (`ast`, SVG) | Reproduzível sem instalar nada | sim (plano aprovado) |
| Testes | `pytest` + `httpx` no host, pela borda | Exercita o mesmo caminho do avaliador | sim (plano aprovado) |
| Pasta `desafio/` | Não versionar | O enunciado continua no repositório base | sim (plano aprovado) |
| `.specs/` no fork público | Versionar | Registro do handoff ao agente | sim (plano aprovado) |
| `GET` do resultado de relatório inexistente ou não concluído | 404 | O contrato não define | sim (plano aprovado) |
| Push de `main` e tags | Só com autorização explícita | Publicação | sim (autorizado) |
| Commits direto na `main` | Sim | O desafio exige trabalhar na `main` do fork (exceção à regra de criar branch) | sim (plano aprovado) |

**Perguntas em aberto:** nenhuma. O spike (T12) respondeu: o LiteLLM não emenda outra resposta após erro no meio do stream; o timeout em stream vale por trecho; são 2 tentativas por destino (1 em timeout).

## Requisitos e critérios de aceite

Todos são obrigatórios. A coluna "Prova" é o que será executado na verificação final.

### DIAG — Diagnóstico e caracterização

| ID | WHEN / THEN | Prova |
|---|---|---|
| DIAG-01 | WHEN o leitor abre "Diagnóstico da v1" THEN o README SHALL trazer as 4 dores, cada uma com comando, resultado observado (status, tempo, `/admin/calls`) e `arquivo:linha` em `app/` | Leitura do README |
| DIAG-02 | WHEN se compara a tag `v1-coupled` com a base THEN `app/` SHALL ser idêntico | `git diff upstream/main v1-coupled -- app/` vazio |
| CHAR-01 | WHEN a suíte roda THEN ela SHALL fixar o corpo (campos e valores) das 4 features, com pelo menos um erro de entrada por feature | Revisão da suíte |
| CHAR-02 | WHEN o comando documentado roda na `v1-coupled` e na `v2-decoupled` THEN a suíte SHALL passar nas duas | Execução nos dois checkouts |
| CHAR-03 | WHEN se compara as tags THEN a suíte SHALL ser idêntica | `git diff v1-coupled v2-decoupled -- tests/characterization/` vazio |

### MET — Métrica de acoplamento

| ID | WHEN / THEN | Prova |
|---|---|---|
| MET-01 | WHEN o script mede um checkout THEN SHALL gravar `component,ca,ce,i,a,d` e um gráfico A × I com a Main Sequence, na régua do requisito 3 | Testes do script |
| MET-02 | WHEN `metrics/results/` é listado THEN SHALL conter CSV e gráfico de `v1-coupled`, `v2-decoupled` e `main` | `ls metrics/results` |
| MET-03 | WHEN o script da `main` roda sobre um checkout de `v1-coupled` THEN SHALL reproduzir o CSV versionado | `git worktree add` + medir + `git diff --no-index` |
| MET-04 | WHEN se mede a v1 THEN os valores SHALL bater com o cálculo à mão (tabela no design) | Testes do script |
| MET-05 | WHEN se mede a `main` THEN nenhum componente SHALL estar na zona de dor (A<0,5 e I<0,5 e D≥0,5), salvo os declarados no ADR; gateway e features nunca são exceção | CSV da main |
| MET-06 | WHEN se inspeciona a `main` THEN o código que chama o gateway SHALL estar em um único componente, identificado no README, importado só pelo ponto de composição | `grep -rn "adapters.gateway\|from .adapters\|openai" app/helpdesk` |

### REF — Plano e refatoração

| ID | WHEN / THEN | Prova |
|---|---|---|
| REF-01 | WHEN se abre `docs/refactoring-plan.md` THEN SHALL conter componentes-alvo, estratégia de cada um, critério de pronto, piloto com medição antes e depois, ao menos uma revisão justificada e o handoff ao agente | Leitura |
| REF-02 | WHEN se faz checkout de `v2-decoupled` THEN a aplicação SHALL chamar modelos só pelo gateway, com nomes lógicos e chave do gateway, com o comportamento externo inalterado | Suíte + `/admin/calls` + greps |

### GW — Gateway

| ID | WHEN / THEN | Prova |
|---|---|---|
| GW-01 | WHEN se procura modelo físico em `app/` THEN SHALL não haver ocorrência | `grep -rE "gpt-fake\|claude-fake" app/` |
| GW-02 | WHEN se inspeciona o serviço `app` THEN SHALL não receber chaves de provider por código, variável, `env_file` ou arquivo montado | `grep -rE "FAKE_OPENAI_KEY\|FAKE_ANTHROPIC_KEY\|sk-fake-openai\|sk-ant-fake" app/`; `docker compose exec app env`; `docker compose config` |
| GW-03 | WHEN se troca o modelo físico na config do gateway e se reinicia só o gateway THEN a próxima chamada SHALL aparecer em `/admin/calls` com o novo modelo, sem reinício do `app` | `docker compose restart gateway && docker compose up -d --wait gateway`; `docker inspect -f '{{.State.StartedAt}}'` do app antes e depois |
| GW-04 | WHEN o roteiro de governança roda THEN SHALL haver uma recusa por orçamento e uma por limite de requisições, sem novas chamadas em `/admin/calls` | Roteiro do README |
| GW-05 | WHEN o primário de uma capacidade está em `error_500` THEN a feature SHALL responder com sucesso, com no máximo as tentativas declaradas no primário e depois o equivalente no outro provider | `/admin/failures` + `/admin/calls` |
| GW-06 | WHEN os dois large estão em `error_500` THEN cada feature SHALL se comportar como a tabela de fallback | Cenário com as 4 features |
| GW-07 | WHEN há falha transitória THEN SHALL haver timeout explícito e retry limitado com backoff, em um único lugar (sem multiplicação SDK × gateway × app) | Contagem em `/admin/calls` |

### FLX — Fluxos (sempre por `localhost:8000`)

| ID | WHEN / THEN | Prova |
|---|---|---|
| FLX-01 | WHEN F1 é chamada em modo normal THEN SHALL entregar o resultado completo em ≤3 s | `curl -w '%{time_total}'` |
| FLX-02 | WHEN F2 é chamada com `curl -N` THEN o primeiro trecho SHALL chegar em ≤1,5 s e antes da metade do tempo total; `Content-Type: text/event-stream` | Script que carimba o tempo de cada trecho |
| FLX-03 | WHEN o primário da F2 está em `midstream_error` THEN o cliente SHALL receber `event: error` com `{"ticket_id","message":"A geração foi interrompida"}` e o stream SHALL terminar | `curl -N` |
| FLX-04 | WHEN se pede o mês inteiro THEN SHALL responder `202` em ≤1 s com `Location` e `Retry-After` | `curl -i -w` |
| FLX-05 | WHEN a tarefa conclui THEN o status SHALL responder `303` para o resultado, com `total_tickets=5000` e chamadas `topics` em `/admin/calls` | Polling + `/admin/calls` |
| FLX-06 | WHEN os dois providers inteiros estão em `error_500` THEN a tarefa SHALL chegar a `failed` com motivo em ≤60 s e nunca ficar presa em `running` | Cenário |
| FLX-07 | WHEN o primário da F1 está em `timeout` THEN F1 SHALL responder (sucesso ou erro explícito) em ≤15 s; o mesmo vale para toda feature síncrona | Cenário |
| FLX-08 | WHEN qualquer cenário acima roda THEN SHALL não haver 504 da borda | Todos os cenários |

### DEC — Decisões

| ID | WHEN / THEN | Prova |
|---|---|---|
| DEC-01 | WHEN se lista `docs/adr/` THEN SHALL haver ADRs de: gateway e posição; capacidades e mapeamento; modo de execução (único, seção por feature); fallback; governança; leitura da métrica, cada um com `Nível:` | Leitura |
| DEC-02 | WHEN se agrupa por nível THEN SHALL haver ≥1 corporativa, ≥1 solução, ≥1 software | `grep -h "Nível:" docs/adr/*.md` |
| DEC-03 | WHEN se lê o ADR de fallback THEN SHALL trazer, por feature, a decisão do modelo fraco e a evidência observada no provider | Leitura |
| DEC-04 | WHEN se lê o ADR de execução THEN cada seção SHALL citar as características do contrato e a pergunta da árvore de decisão, e o código SHALL bater | Leitura + cenários |
| DEC-05 | WHEN há serviço no compose além de `provider-fake`, `edge`, `app`, `gateway` THEN SHALL haver ADR ligando-o a um requisito | `docker compose config --services` |

### DOC / RST — README e restrições

| ID | WHEN / THEN | Prova |
|---|---|---|
| DOC-01 | WHEN se abre o README THEN SHALL conter as 10 seções (checklist abaixo) | Checklist |
| DOC-02 | WHEN num clone limpo se roda `cp .env.example .env && docker compose up -d --build --wait` THEN `/health` SHALL responder 200 sem passo manual | Clone limpo |
| RST-01 | WHEN se compara com a base THEN `provider-fake/`, `edge/` e `data/` SHALL estar intactos | `git diff --stat upstream/main -- provider-fake edge data` vazio |
| RST-02 | WHEN se inspeciona THEN a app SHALL continuar em Python 3.12 + FastAPI, evoluída (não reescrita) | `git log` e `Dockerfile` |
| RST-03 | WHEN a avaliação roda THEN SHALL não depender de provider real nem serviço externo além de imagens públicas | Clone limpo |

## Checklist do README (DOC-01)

- [ ] 1. Visão geral (1–2 parágrafos, incluindo a queda de um provider)
- [ ] 2. Diagnóstico da v1
- [ ] 3. Como rodar (subida, caracterização, métrica — comandos exatos)
- [ ] 4. Métrica (leitura dos 3 gráficos e exceções)
- [ ] 5. Tabela de capacidades (nome, feature, primário, fallback, modelo fraco, máx. tentativas por destino)
- [ ] 6. Tabela de fallback (resposta e status sem large)
- [ ] 7. Fluxos (modo e `curl` exato por feature)
- [ ] 8. Troca de modelo (arquivo, alteração, comando)
- [ ] 9. Roteiro de governança
- [ ] 10. Mapa de decisões (ADR, nível, resumo)

Também no README: identificação do componente que chama o gateway (MET-06) e campos extras de contrato, se houver.

## Casos de borda

- Período sem tickets (CHAR-01, FLX-05): relatório vazio, `total_tickets=0`
- `start > end` continua 422 no `POST` (CHAR-01, FLX-04)
- `id` de relatório desconhecido → 404 (FLX-05)
- Falha antes do primeiro trecho da F2 → status HTTP de erro, não um stream 200 (FLX-07)
- Stream que termina sem marcador de fim → tratado como interrompido (FLX-03)
- Lote que falha em todos os destinos → tarefa `failed`, lotes restantes cancelados (FLX-06)
- Provider em `slow` ou `timeout` → mesmos limites de 15 s / 60 s (FLX-06, FLX-07)
- Modelo devolve valor fora do permitido → 502, como hoje (CHAR-01)

## Rastreabilidade

Cada ID é coberto por pelo menos uma tarefa em `tasks.md` (coluna "Requisitos"). Status: verificados em `validation.md`; FLX-02 com ressalva nesta máquina.
