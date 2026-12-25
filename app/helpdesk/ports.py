from datetime import date
from typing import Protocol


class LLMGateway(Protocol):
    async def complete(self, capability: str, task: str, content: str) -> str:
        """Pede uma capacidade lógica e devolve o texto da resposta.

        Levanta `LLMUnavailable` quando nenhum destino responde dentro do teto da capacidade.
        """
        ...


class TicketSource(Protocol):
    def in_period(self, start: date, end: date) -> list[dict]:
        """Tickets criados entre as duas datas, inclusive."""
        ...
