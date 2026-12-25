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
