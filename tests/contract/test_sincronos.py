"""F1 e F4: síncronos, com retry e fallback no gateway e teto de tempo (FLX-01, FLX-07, GW-05/06)."""

import time

import pytest
from conftest import TICKET

CLASSIFICATION = "/tickets/classification"
EXTRACTION = "/tickets/extraction"
EXPECTED = {CLASSIFICATION: {"ticket_id": "TK-00042", "category": "delivery", "priority": "high"},
            EXTRACTION: {"ticket_id": "TK-00042", "order_number": "#481516", "product": None}}
UNAVAILABLE = {"detail": "Modelo indisponível no momento"}


def timed_post(client, route):
    started = time.monotonic()
    response = client.post(route, json=TICKET)
    return response, time.monotonic() - started


def test_classificacao_responde_em_ate_3_segundos(client, provider):
    response, elapsed = timed_post(client, CLASSIFICATION)

    assert (response.status_code, response.json()) == (200, EXPECTED[CLASSIFICATION])
    assert elapsed <= 3


@pytest.mark.parametrize("mode", ["error_500", "error_429"])
@pytest.mark.parametrize("route", [CLASSIFICATION, EXTRACTION])
def test_primario_com_falha_transitoria_tenta_duas_vezes_e_usa_o_equivalente(client, provider, route, mode):
    provider.fail_model("gpt-fake-large", mode)

    response, _ = timed_post(client, route)

    assert (response.status_code, response.json()) == (200, EXPECTED[route])
    assert provider.models_called() == ["gpt-fake-large", "gpt-fake-large", "claude-fake-large"]


@pytest.mark.parametrize("route", [CLASSIFICATION, EXTRACTION])
def test_primario_travado_nao_repete_e_responde_em_ate_15_segundos(client, provider, route):
    provider.fail("openai", "timeout")

    response, elapsed = timed_post(client, route)

    assert (response.status_code, response.json()) == (200, EXPECTED[route])
    assert elapsed <= 15
    assert provider.models_called() == ["gpt-fake-large", "claude-fake-large"]


def test_sem_modelo_large_a_classificacao_usa_o_mini(client, provider):
    provider.fail_large()

    response, _ = timed_post(client, CLASSIFICATION)

    assert (response.status_code, response.json()) == (200, EXPECTED[CLASSIFICATION])
    assert provider.models_called() == ["gpt-fake-large"] * 2 + ["claude-fake-large"] * 2 + ["gpt-fake-mini"]


def test_sem_modelo_large_a_extracao_falha_sem_chamar_mini(client, provider):
    provider.fail_large()

    response, _ = timed_post(client, EXTRACTION)

    assert (response.status_code, response.json()) == (503, UNAVAILABLE)
    assert provider.models_called() == ["gpt-fake-large"] * 2 + ["claude-fake-large"] * 2


@pytest.mark.parametrize("mode", ["error_500", "timeout"])
@pytest.mark.parametrize("route", [CLASSIFICATION, EXTRACTION])
def test_sem_nenhum_destino_responde_erro_explicito_em_ate_15_segundos(client, provider, route, mode):
    provider.fail_all(mode)

    response, elapsed = timed_post(client, route)

    assert (response.status_code, response.json()) == (503, UNAVAILABLE)
    assert elapsed <= 15
