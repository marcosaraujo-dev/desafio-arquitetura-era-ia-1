# 0001. Aceitar dois providers e limitar o gasto mensal com IA

- Status: aceita
- Data: 2026-12-25
- Nível: corporativa

## Contexto

Na última instabilidade de um provider, metade do helpdesk parou. O relatório mensal da v1 gasta cerca de US$ 0,85 por execução e continua gerando depois que o proxy desiste, sem ninguém para receber. Não havia limite de gasto em lugar nenhum.

## Opções consideradas

1. Um provider só: contrato e operação mais simples, e uma queda para tudo.
2. Dois providers homologados (OpenAI e Anthropic), com modelo equivalente em cada um, e teto de gasto por aplicação.
3. Qualquer provider, a critério de cada time: sem controle de credencial nem de custo.

## Decisão

Opção 2. A empresa aceita **OpenAI e Anthropic**. Toda capacidade precisa de um destino equivalente no outro provider. Cada aplicação tem chave própria no gateway, com teto de **US$ 50 por 30 dias** para o helpdesk.

Conta do teto: um relatório mensal custa ~US$ 0,85; US$ 50 comportam dezenas de relatórios e o tráfego interativo com folga, e ainda interrompem um laço descontrolado.

## Consequências

- Incluir um provider novo é uma decisão neste nível, com revisão deste ADR.
- Estourado o teto, as features síncronas respondem 503 e o relatório falha, até a janela virar ou o teto mudar. É uma parada deliberada.
- É preciso acompanhar o gasto da chave (`/key/info` no gateway).

## Evidência

`gateway/start.py` cria a chave `helpdesk-app` com `max_budget: 50` e `budget_duration: "30d"`:

```bash
curl -s "localhost:4000/key/info?key=sk-helpdesk-app-0001" -H "Authorization: Bearer sk-master-local-0001"
```
