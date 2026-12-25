from collections.abc import AsyncIterator
from datetime import date
from typing import Protocol

from .schemas import ReportJob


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


class JobStore(Protocol):
    def create(self) -> ReportJob:
        """Registra um pedido novo, no estado pending."""
        ...

    def get(self, job_id: str) -> ReportJob | None:
        """O pedido, ou None se o identificador for desconhecido."""
        ...
