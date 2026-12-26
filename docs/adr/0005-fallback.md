# 0005. Fallback técnico para todas as capacidades e modelo fraco por feature

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

Todo destino pode falhar ou travar. Os `large` são equivalentes; os `mini` não. Medição no provider por HTTP (`python docs/evidencias/comparar_modelos.py`, saída em `docs/evidencias/comparar_modelos.txt`):

```
classify: 0 respostas diferentes em 200
extract.order_number: 31 diferentes em 200
extract.product: 37 diferentes em 200
  exemplo TK-00002: large={'order_number': '#605065', ...} mini={'order_number': '#530720', ...}
suggest: large=2402 caracteres, mini=1066 caracteres
topics (lote de 150): saída idêntica = True
```

## Opções consideradas

Por feature, sem nenhum `large`: responder com o `mini` ou falhar explicitamente.

## Decisão

**Fallback técnico (todas):** 2 tentativas no primário para 429 e 5xx, com backoff; timeout não é repetido; depois o `large` do outro provider, com a mesma regra.

A pergunta para o modelo fraco é: uma resposta pior é melhor que nenhuma, para quem consome?

### F1 classificar: aceitar o mini

A saída é idêntica na amostra (0 em 200). Sem resposta, o cliente fica sem confirmação na abertura do ticket. **Sem large: 200.**

### F2 sugerir resposta: aceitar o mini

O texto é menos completo (1.066 contra 2.402 caracteres), mas um atendente lê e edita antes de enviar. Um rascunho curto ajuda mais que uma tela vazia. **Sem large: 200 em stream.**

### F3 relatório de temas: aceitar o mini

Os temas saem idênticos. **Sem large: 202 e tarefa `done`.**

### F4 extrair dados: falhar

O mini pega o número da nota fiscal como número do pedido (TK-00002) e perde o produto. Como não há revisão humana, isso gera troca errada, com custo de frete, estoque e cliente. **Sem large: 503**, e a automação tenta depois ou manda para triagem manual.

### Sem nenhum destino

F1, F2 e F4 respondem 503; F3 termina em `failed` com motivo.

## Consequências

- Máximo de chamadas por requisição: 6 (F1, F2), 4 (F4), 6 por lote (F3).
- O único modelo fraco configurado é o `gpt-fake-mini`, da OpenAI. O `claude-fake-mini` existe no provider, mas a medição acima só comparou os modelos da OpenAI, e por isso ele não é destino. Com a OpenAI inteira fora e o `claude-fake-large` fora, F1 e F2 respondem 503 e a F3 termina em `failed`; a degradação para o mini não cobre esse caso.
- Na F2, o grupo `sugestao-fallback` tem a sua própria entrada em `fallbacks`: um stream que abre com 200 e trava antes do primeiro texto é tratado pelo grupo que o abriu, e sem a entrada a requisição terminava em 503 sem tentar o mini. Depois do primeiro texto não há fallback: sai `event: error`.
- A resposta não informa que veio do fallback; isso é visível no gateway e em `/admin/calls`.
- A aceitação do mini depende do comportamento observado. Trocar o modelo fraco exige repetir a medição.
- Sem circuit breaker (`disable_cooldowns: true`): com o primário fora, cada requisição paga as tentativas nele antes de seguir.

## Evidência

`gateway/config.yaml` (`fallbacks`, `retry_policy`, `timeout`). Com `gpt-fake-large` em `error_500`, `/admin/calls` mostra `gpt-fake-large, gpt-fake-large, claude-fake-large`. Com os dois `large` em `error_500`, a F4 responde 503 sem nenhuma chamada a `mini`. Testes: `tests/contract/`.
