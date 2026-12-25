# 0008. Ler a métrica de acoplamento com uma exceção declarada

- Status: aceita
- Data: 2026-12-25
- Nível: software

## Contexto

Na v1, `config`, `llm` e `schemas` estavam na zona de dor (A < 0,5, I < 0,5 e D ≥ 0,5). A fórmula coloca ali **todo módulo concreto sem dependências que tenha algum dependente**, volátil ou não.

## Opções consideradas

1. Forçar `schemas` para fora da zona com um import ou uma classe abstrata artificial.
2. Declarar `schemas` estável por natureza.
3. Espalhar os tipos pelas features: duplica contrato.

## Decisão

Opção 2, **só para `schemas`**: tipos de valor do domínio (entradas, resultados, estado do relatório) e o erro `LLMUnavailable`. Mudam quando o contrato do helpdesk muda, que é fixo neste desafio, e não têm lógica que varie por implementação.

`config` **não** foi declarado exceção: era volátil (modelos, chaves, URLs) e deixou de existir. O gateway e as features não são exceção.

## Consequências

- Acrescentar comportamento a `schemas` invalida a justificativa.
- `adapters.tickets` está em I = 0,50 e D = 0,50, na fronteira (a zona exige I < 0,5). A dependência dele da porta `TicketSource` é real, não um import para mudar o número.

## Evidência

`metrics/results/main.csv`: único componente na zona de dor é `schemas` (Ca=8, Ce=0, D=1,00).
