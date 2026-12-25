# 0009. Inverter dependências por portas, com um único adapter do gateway e tarefas em memória

- Status: aceita
- Data: 2026-12-25
- Nível: software

## Contexto

Na v1 as features importavam os clientes dos SDKs. O relatório passou a rodar depois da resposta HTTP e precisa guardar estado. Sobreviver a reinício não é cobrado.

## Opções consideradas

1. Cada feature com seu cliente HTTP.
2. Portas (`Protocol`) e adapters montados no ponto de composição.
3. Para as tarefas: fila e worker externos, ou `asyncio` no próprio processo.

## Decisão

`ports.py` tem `LLMGateway`, `TicketSource` e `JobStore`. Só `adapters/gateway.py` importa o SDK, e só `main.py` importa os adapters. O relatório roda como tarefa `asyncio` no mesmo processo, com o estado em memória.

## Consequências

- Trocar o armazenamento ou o cliente muda um adapter.
- A aplicação precisa de **um único processo** do uvicorn: com vários, o status seria consultado no processo errado.
- Reiniciar o `app` perde as tarefas e o status passa a responder 404. Se isso for exigido, este é o ponto para fila e armazenamento persistente.

## Evidência

`grep -rn "openai\|adapters" app/helpdesk --include=*.py` e `metrics/results/main.csv` (`ports`: A=1,00, D=0,12).
