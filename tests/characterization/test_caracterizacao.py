"""Caracterização: os resultados da v1 (casos.json), pela borda, no contrato atual da main.

Os casos (entrada, status e corpo exatos) estão em casos.json, capturados da v1-coupled.
"""

import json
import os
import time
from pathlib import Path

import httpx
import pytest

BASE_URL = os.environ.get("HELPDESK_URL", "http://localhost:8000")
CASOS = json.loads((Path(__file__).parent / "casos.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def cliente():
    with httpx.Client(base_url=BASE_URL, timeout=40) as client:
        yield client


@pytest.mark.parametrize("caso", CASOS, ids=[caso["nome"] for caso in CASOS])
def test_resposta_identica_a_v1(cliente, caso):
    resposta = cliente.post(caso["rota"], json=caso["entrada"])
    if resposta.status_code == 202:
        resposta = _relatorio_pronto(cliente, resposta)

    assert resposta.status_code == caso["status"]
    assert _corpo(resposta, caso["entrada"]) == caso["resposta"]


def _relatorio_pronto(cliente: httpx.Client, aceito: httpx.Response) -> httpx.Response:
    """F3 passou a ser assíncrona: acompanha o status e busca o resultado."""
    limite = time.monotonic() + 60
    while time.monotonic() < limite:
        status = cliente.get(aceito.headers["location"], follow_redirects=False)
        if status.status_code == 303:
            return cliente.get(status.headers["location"])
        assert status.json()["state"] in ("pending", "running"), status.text
        time.sleep(1)
    raise AssertionError("o relatório não terminou a tempo")


def _corpo(resposta: httpx.Response, entrada: dict) -> dict:
    """F2 passou a ser streaming: remonta o texto a partir dos eventos."""
    if not resposta.headers["content-type"].startswith("text/event-stream"):
        return resposta.json()
    linhas = [linha[5:] for linha in resposta.text.splitlines() if linha.startswith("data:")]
    texto = "".join(json.loads(linha).get("chunk", "") for linha in linhas)
    return {"ticket_id": entrada["ticket_id"], "suggestion": texto}


def test_health(cliente):
    resposta = cliente.get("/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}
