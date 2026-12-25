# 0006. Concentrar chaves, limites, retry e fallback no gateway

- Status: aceita
- Data: 2026-12-25
- Nível: solução

## Contexto

Retry configurado em SDK, gateway e aplicação se multiplica. As chaves dos providers chegavam à aplicação por `env_file`. Não havia orçamento nem limite de requisições.

## Opções consideradas

1. Resiliência na aplicação: repetida em cada serviço.
2. Resiliência no gateway, teto de tempo na aplicação.
3. Os dois lados com retry: tentativas multiplicadas.

## Decisão

Opção 2.

| Mecanismo | Onde | Configuração |
|---|---|---|
| Credenciais dos providers | gateway | `compose.yaml` |
| Retry, backoff, timeout por tentativa, fallback | gateway | `gateway/config.yaml` |
| SDK sem retry (`max_retries=0`) | aplicação | `adapters/gateway.py` |
| Teto de tempo por capacidade e erro 503 | aplicação | `main.py` (`DEADLINES`) |
| Orçamento e rpm | gateway, por chave virtual | `gateway/start.py` |

Chaves: `helpdesk-app` (US$ 50 por 30 dias, sem rpm, porque um relatório faz dezenas de chamadas em menos de um minuto), `demo-orcamento` e `demo-limite` só para o roteiro. São criadas na subida do gateway, sem passo manual.

## Consequências

- Um lugar só para auditar tentativas e custo.
- A recusa por limite chega à aplicação como erro e vira 503, sem distinção para o usuário.
- O gasto é calculado com os preços declarados em `gateway/config.yaml`.
- As chaves do `.env.example` são valores locais de demonstração; um ambiente real usa um cofre de segredos.

## Evidência

Roteiro de governança no README. Recusa por orçamento: `429 Budget has been exceeded`; por limite: `429 Rate limit exceeded`; `/admin/calls` não cresce nas recusas. `docker compose exec app env` não mostra chave de provider.
