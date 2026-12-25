"""Apoio dos testes de contrato: borda (:8000), provider-fake (/admin) e gateway (:4000)."""

import os

import httpx
import pytest

# Padrão: a borda oficial. Só mude para contornar interferência local na porta 8000 (ver README).
BASE_URL = os.environ.get("HELPDESK_URL", "http://localhost:8000")
ADMIN_URL = "http://localhost:8090/admin"
TICKET = {"ticket_id": "TK-00042",
          "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}
PRIMARY = {"classify": "gpt-fake-large", "extract": "gpt-fake-large",
           "suggest": "claude-fake-large", "topics": "claude-fake-large"}
FALLBACK = {"classify": "claude-fake-large", "extract": "claude-fake-large",
            "suggest": "gpt-fake-large", "topics": "gpt-fake-large"}


class Provider:
    """Controle do provider simulado."""

    def reset(self) -> None:
        httpx.post(f"{ADMIN_URL}/reset").raise_for_status()

    def fail(self, provider: str, mode: str, model: str | None = None) -> None:
        body = {"provider": provider, "mode": mode} | ({"model": model} if model else {})
        httpx.post(f"{ADMIN_URL}/failures", json=body).raise_for_status()

    def fail_model(self, model: str, mode: str) -> None:
        self.fail("openai" if model.startswith("gpt") else "anthropic", mode, model)

    def fail_large(self, mode: str = "error_500") -> None:
        self.fail_model("gpt-fake-large", mode)
        self.fail_model("claude-fake-large", mode)

    def fail_all(self, mode: str = "error_500") -> None:
        self.fail("openai", mode)
        self.fail("anthropic", mode)

    def calls(self) -> list[dict]:
        """Chamadas recebidas, da mais antiga para a mais nova."""
        return list(reversed(httpx.get(f"{ADMIN_URL}/calls", params={"last": 5000}).json()))

    def models_called(self) -> list[str]:
        return [call["model"] for call in self.calls()]


@pytest.fixture
def provider():
    control = Provider()
    control.reset()
    yield control
    control.reset()


@pytest.fixture(scope="session")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=60) as session:
        yield session
