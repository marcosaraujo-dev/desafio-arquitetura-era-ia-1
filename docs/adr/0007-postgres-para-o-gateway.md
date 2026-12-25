# 0007. Adicionar um Postgres para o estado do gateway

- Status: aceita
- Data: 2026-12-25
- Nível: software

## Contexto

O requisito 5 exige chave com orçamento e chave com limite de requisições. No LiteLLM, chaves virtuais e gasto exigem banco: `/key/generate` recusa sem `DATABASE_URL`.

## Opções consideradas

1. Só a `master_key`, sem banco: não há orçamento por chave.
2. Postgres no compose.
3. Banco gerenciado externo: o avaliador precisa subir tudo localmente.

## Decisão

Opção 2: serviço `db` (`postgres:16-alpine`), usado só pelo gateway. As chaves são criadas pelo próprio contêiner do gateway (`start.py`), sem serviço extra de inicialização, e o healthcheck só passa com as chaves prontas.

## Consequências

- Mais um serviço para operar.
- Sem volume nomeado: `docker compose down` descarta gasto e chaves, que são recriadas na subida. Em produção o volume seria obrigatório para o orçamento valer entre recriações.

## Evidência

`docker compose config --services` lista `db`; `docker compose logs gateway | grep "chave pronta"`.
