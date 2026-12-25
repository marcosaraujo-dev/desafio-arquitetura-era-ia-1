from collections.abc import AsyncIterator
from datetime import date
from typing import Protocol


class LLMGateway(Protocol):
    async def complete(self, capability: str, task: str, content: str) -> str:
        """Pede uma capacidade lógica e devolve o texto da resposta.

        Levanta `LLMUnavailable` quando nenhum destino responde dentro do teto da capacidade.
        """
        ...

    def stream(self, capability: str, task: str, content: str) -> AsyncIterator[str]:
        """Entrega o texto em trechos não vazios, conforme é gerado.

        Levanta `LLMUnavailable` se o primeiro trecho não chegar dentro do teto ou se a
        geração for interrompida.
        """
        ...


class TicketSource(Protocol):
    def in_period(self, start: date, end: date) -> list[dict]:
        """Tickets criados entre as duas datas, inclusive."""
        ...
