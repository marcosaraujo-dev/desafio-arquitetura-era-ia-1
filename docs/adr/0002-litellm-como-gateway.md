# 0002. Colocar o LiteLLM Proxy entre a aplicação e os providers

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

A v1 depende de detalhes voláteis: provider, nome de modelo, formato de API e credencial (`config.py` e `llm.py`). Trocar um modelo exige reconstruir a imagem. Retry e timeout eram os padrões dos SDKs (600 s, 2 retries) contra uma borda de 30 s.

## Opções consideradas

1. Abstração só dentro da aplicação: resolve o acoplamento de código, mas modelo e chave continuam no deploy da aplicação.
2. LiteLLM Proxy self-hosted: chaves virtuais, orçamento, rpm, retry e fallback por configuração, com os dois formatos de provider.
3. Gateway próprio: controle total, e mais um produto para manter.
4. Gateway SaaS: excluído pelo enunciado.

## Decisão

Opção 2, imagem `ghcr.io/berriai/litellm:v1.102.1`, serviço `gateway`. Fica **atrás da aplicação**: a borda continua falando com o `app`, e só o `app` fala com o gateway. A aplicação usa um único formato (Chat Completions); a tradução para o formato Messages é do gateway.

## Consequências

- Modelo, provider, credencial, custo, limites e resiliência mudam sem tocar em `app/`.
- Mais um ponto de falha e um salto de rede (o primeiro trecho do stream sai em ~0,8 s, igual ao provider).
- O gateway precisa de Postgres ([0007](0007-postgres-para-o-gateway.md)) e a primeira subida demora (migração do banco).

## Evidência

`compose.yaml` (serviço `gateway`) e `gateway/`. Trocar `model` em `gateway/config.yaml` e rodar `docker compose restart gateway` muda o modelo em `/admin/calls` sem reiniciar o `app`.
