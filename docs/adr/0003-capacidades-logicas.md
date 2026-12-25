# 0003. Expor uma capacidade lógica por feature

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

A aplicação não pode conhecer modelo físico. Os modelos `large` dos dois providers dão a mesma saída; os `mini` são mais rápidos, baratos e piores em parte das tarefas.

## Opções consideradas

1. Nomes por tamanho (`modelo-grande`, `modelo-rapido`): a aplicação ainda escolhe o tamanho.
2. Uma capacidade por feature: cada uma tem política própria de tempo e fallback.
3. Uma capacidade única: impossível ter políticas diferentes.

## Decisão

Opção 2. Os nomes descrevem o que a aplicação pede:

| Capacidade | Feature | Primário | Fallback técnico | Modelo fraco |
|---|---|---|---|---|
| `classificacao` | F1 | gpt-fake-large | claude-fake-large | gpt-fake-mini |
| `sugestao` | F2 | claude-fake-large | gpt-fake-large | gpt-fake-mini |
| `relatorio-temas` | F3 | claude-fake-large | gpt-fake-large | gpt-fake-mini |
| `extracao` | F4 | gpt-fake-large | claude-fake-large | nenhum |

O primário mantém o provider que cada feature já usava na v1, para não mudar comportamento.

No gateway, **cada destino é um grupo próprio** (`x`, `x-fallback`, `x-economico`). Dois destinos com o mesmo nome seriam balanceados, não usados em ordem.

## Consequências

- Trocar modelo é editar um bloco de `gateway/config.yaml`, **incluindo os preços**: preço errado corrompe o orçamento.
- Uma feature nova pede uma capacidade nova no gateway.

## Evidência

`grep -rE "gpt-fake|claude-fake" app/` não retorna nada. `/admin/calls` mostra o modelo físico de cada capacidade.
