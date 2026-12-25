"""Caracterização da v1: fixa o que a aplicação recebida responde hoje, pela borda.

Os casos (entrada, status e corpo exatos) estão em casos.json, capturados da v1-coupled.
"""

import json
import os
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

    assert resposta.status_code == caso["status"]
    assert resposta.json() == caso["resposta"]


def test_health(cliente):
    resposta = cliente.get("/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}
