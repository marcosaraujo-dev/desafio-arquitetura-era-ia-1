from typing import Protocol


class LLMGateway(Protocol):
    def complete(self, capability: str, task: str, content: str) -> str:
        """Pede uma capacidade lógica e devolve o texto da resposta."""
        ...
