# Plano de refatoração

## Ponto de partida (v1-coupled)

Fonte: [`metrics/results/v1-coupled.csv`](../metrics/results/v1-coupled.csv).

| Componente | Ca | Ce | I | A | D | Zona de dor |
|---|---|---|---|---|---|---|
| config | 6 | 0 | 0,00 | 0 | 1,00 | sim |
| schemas | 5 | 0 | 0,00 | 0 | 1,00 | sim |
| llm | 4 | 1 | 0,20 | 0 | 0,80 | sim |
| tickets | 1 | 1 | 0,50 | 0 | 0,50 | no limite (I não é < 0,5) |
| demais | | | ≥ 0,75 | 0 | ≤ 0,25 | não |

## Componentes-alvo e estratégia

| Alvo | Problema | Estratégia | Resultado esperado |
|---|---|---|---|
| `llm` | quatro features dependem de dois SDKs concretos | **inverter a dependência**: `ports.LLMGateway` (Protocol) e um único `adapters.gateway` | `llm` deixa de existir; `ports` com A=1 |
| `config` | todos leem constantes voláteis (modelos, URLs, chaves) | **reduzir Ca**: modelos e chaves saem para o gateway; o ambiente é lido no ponto de composição e os valores são injetados | `config` deixa de existir |
| `tickets` | feature presa à leitura de arquivo | **aumentar A** na fronteira: `ports.TicketSource` e `adapters.tickets` | relatório depende de abstração |
| `schemas` | tipos de valor, importados por todos | manter e declarar estável por natureza no ADR da métrica | exceção única |

`config` não pode só ter o `Ca` reduzido: um módulo concreto sem dependências (Ce=0) com um único dependente continua com I=0, A=0 e D=1. Ele também é volátil, então não cabe declará-lo estável.

## Critério de pronto

1. Nenhum componente na zona de dor (A < 0,5 e I < 0,5 e D ≥ 0,5), exceto `schemas`.
2. Só `adapters.gateway` importa o SDK; só `main` importa os adapters.
3. A suíte de caracterização passa sem alteração.

## Piloto

Componente: `classification`, a feature mais simples (saída curta e valores fixos). Passos: criar `ports.LLMGateway` e `adapters.gateway`, migrar só essa feature, medir antes e depois.

As demais features continuam em `llm` durante o piloto.

## Resultado do piloto (`classification`)

Suíte de caracterização: 17 de 17 sem alteração. `/admin/calls`: as chamadas continuam nos mesmos modelos físicos, agora por meio do gateway.

| Componente | Antes (Ca, Ce, I, A, D) | Depois (Ca, Ce, I, A, D) |
|---|---|---|
| classification | 1, 3, 0,75, 0, 0,25 | 1, 2, 0,67, 0, 0,33 |
| llm | 4, 1, 0,20, 0, 0,80 (dor) | 3, 1, 0,25, 0, 0,75 (dor) |
| config | 6, 0, 0,00, 0, 1,00 (dor) | 5, 0, 0,00, 0, 1,00 (dor) |
| ports | não existia | 2, 0, 0,00, 1,00, 0,00 |
| adapters.gateway | não existia | 1, 1, 0,50, 0, 0,50 (no limite) |

## Revisão 1 (após o piloto)

1. **A escala deixa de ser feature por feature.** O plano tratava `llm` e `config` como alvos que melhorariam a cada migração. A medição mostrou que não: `llm` foi de D=0,80 para 0,75 e `config` ficou em 1,00 com um dependente a menos. Os dois só saem da zona quando deixam de existir, então as três features restantes migram em um único passo.
2. **`ports` só terá Protocols.** Com A=1 e Ce=0, qualquer classe concreta colocada ali (um erro de domínio, por exemplo) reduz A e, com I=0, pode levar o módulo para a zona de dor. Erros e tipos ficam em `schemas`.
3. **O adapter declara explicitamente a porta que implementa.** `OpenAIGateway(LLMGateway)` torna o contrato visível no código e verificável por um checador de tipos, em vez de depender de coincidência estrutural. Como consequência, o módulo saiu do piloto com I=0,50 e D=0,50, na fronteira da zona (que exige I < 0,5), e o resultado deve ser acompanhado.

**Nota sobre a redação deste item.** A primeira versão (commit `9e52887`) dizia que a herança "é o que sustenta a inversão e a posição na métrica", e o commit `ce2a0a8` a reescreveu. O efeito na métrica existia: no piloto, sem o import da porta o módulo teria I=0 e cairia na zona de dor. A razão para manter a herança é o contrato explícito. No estado final ela não decide a posição: o adapter também depende de `schemas`, e sem a porta ficaria com I=0,50, ainda fora da zona.

## Handoff para o agente de IA

Agente: Claude Code (modelo Claude Sonnet 5.6).

**O que foi entregue ao agente**
- O enunciado do desafio e, a partir dele, a spec, o design e o plano de tarefas em `.specs/features/helpdesk-resiliente/`.
- O `app/` original, a suíte de caracterização (tag `v1-coupled`) e o script de métrica com o oráculo calculado à mão.
- O piloto em `classification` como modelo a repetir nas demais features.
- Restrições: não alterar `provider-fake/`, `edge/` e `data/`; não mudar o comportamento externo; nenhum import criado só para mudar um número.

**Como os juízes foram usados**
- Cada passo só foi aceito com `docker compose up --build --wait` saudável e os 17 casos de caracterização idênticos à v1.
- `/admin/calls` conferiu provider, modelo e tarefa de cada chamada.
- `metrics/measure.py` decidiu se a estrutura melhorou. A aceitação exigia só `schemas` na zona de dor.
- Rejeição prevista: suíte vermelha ou componente novo na zona de dor descartaria a mudança. Nesta escala não houve rejeição.

## Resultado final da refatoração (v2-decoupled)

Fonte: [`metrics/results/v2-decoupled.csv`](../metrics/results/v2-decoupled.csv). `config`, `llm` e `tickets` deixaram de existir. Único componente na zona de dor: `schemas` (tipos de valor, ver ADR 0008).
