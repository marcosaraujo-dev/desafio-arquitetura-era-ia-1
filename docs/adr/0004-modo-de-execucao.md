# 0004. Decidir o modo de execução de cada feature

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

A borda encerra com 504 quem passa 30 s sem enviar bytes e não pode ser alterada. Cada feature tem um contrato diferente. Perguntas usadas: **há alguém esperando agora? cabe no orçamento de latência? é consumível aos poucos?**

## Opções consideradas

Para cada feature: síncrono, streaming (SSE) ou Asynchronous Request-Reply.

## Decisão

### F1 classificar: síncrono

Contrato: o cliente espera a confirmação na tela; saída curta, de valores fixos.

Alguém está esperando agora e a resposta **cabe no orçamento** (~1,1 s, limite de 3 s). Valores fixos não são consumíveis aos poucos. Tentativas: 4 s por destino; pior caso com tudo travado de 12 s; teto na aplicação de 14 s, depois 503.

### F2 sugerir resposta: streaming SSE

Contrato: o atendente olha a tela e começa a ler e editar assim que o texto aparece; saída longa.

Alguém está esperando, ~16 s **não cabem** no orçamento e o texto **é consumível aos poucos**. O assíncrono não serviria: o atendente continuaria sem ver nada até o fim.

- A aplicação só envia o 200 depois do primeiro trecho **com texto**. Falha antes disso vira status de erro.
- `X-Accel-Buffering: no`: a borda bufferiza por padrão.
- Erro no meio, ou stream sem marcador de fim: `event: error`, e o stream termina.
- Tempos: o gateway espera 4 s por trecho em cada destino (`stream_timeout`); a aplicação espera o primeiro trecho por até 13 s.

### F3 relatório de temas: Asynchronous Request-Reply

Contrato: painel interno sem callback; ninguém olhando; o mês são 5.000 tickets.

Ninguém está esperando e o trabalho **não cabe** em uma requisição (34 lotes, ~331 s em sequência). Streaming manteria a conexão aberta sem benefício: o relatório só faz sentido inteiro. Sem callback, o cliente consulta o status (202, `Location`, `Retry-After`, 303).

- 8 lotes em paralelo; o resultado é unido na ordem dos lotes.
- 15 s por tentativa e 50 s por lote; o primeiro lote que falha cancela os demais e a tarefa vai para `failed`.
- `Location` relativo, porque a borda repassa o `Host` sem a porta.

### F4 extrair dados: síncrono

Contrato: alimenta uma automação sem revisão humana.

A automação espera a resposta, que **cabe no orçamento** (~1,1 s) e não é consumível aos poucos: um JSON parcial não serve. Tentativas: 5 s por destino, 10 s no pior caso; teto de 14 s, depois 503. Assíncrono só se justificaria se o volume exigisse fila, o que o contrato não pede.

## Consequências

- F2 e F3 mudaram de contrato. A suíte de caracterização da `main` adapta o consumo e mantém os mesmos valores esperados.
- F3 ganha estado a operar, hoje em memória ([0009](0009-portas-adapter-unico-e-tarefa-em-memoria.md)).
- A conexão da F2 continua aberta durante a geração.
- Uma sugestão gerada pelo fallback antes do primeiro texto tem o primeiro trecho em ~3 a 5 s (primário com erro ou lento); quando vai até o mini, em ~6 a 11 s. Ambos acima de 1,5 s. O limite de 1,5 s vale para o modo normal.

## Evidência

`tests/contract/` cobre cada item. Na máquina de desenvolvimento, o primeiro trecho medido do host por `localhost:8000` chegou ~1 s depois (1,85 s contra 0,84 s pela mesma borda em outra porta, e 0,83 s de um contêiner pela mesma porta publicada). A causa é a inspeção HTTP do antivírus: desligado, o primeiro trecho por `localhost:8000` chega em 0,82 a 1,00 s; religado, volta a ~1,85 s (ver README, "Como rodar").
