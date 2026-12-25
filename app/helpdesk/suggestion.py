import json
from collections.abc import AsyncIterator

from .ports import LLMGateway
from .schemas import LLMUnavailable, TicketInput

CAPABILITY = "sugestao"
INTERRUPTED = "A geração foi interrompida"


async def suggest(ticket: TicketInput, gateway: LLMGateway) -> AsyncIterator[str]:
    """Eventos SSE da sugestão. Só retorna depois do primeiro trecho: falha antes dele
    ainda pode virar status HTTP de erro."""
    chunks = gateway.stream(CAPABILITY, "suggest", ticket.text)
    first = await anext(chunks, None)
    if first is None:
        raise LLMUnavailable(CAPABILITY)
    return _events(ticket.ticket_id, first, chunks)


async def _events(ticket_id: str, first: str, chunks: AsyncIterator[str]) -> AsyncIterator[str]:
    yield _event({"chunk": first})
    try:
        async for chunk in chunks:
            yield _event({"chunk": chunk})
    except LLMUnavailable:
        yield _event({"ticket_id": ticket_id, "message": INTERRUPTED}, "error")
        return
    yield _event({"ticket_id": ticket_id}, "end")


def _event(data: dict, name: str | None = None) -> str:
    prefix = f"event: {name}\n" if name else ""
    return f"{prefix}data: {json.dumps(data, ensure_ascii=False)}\n\n"
