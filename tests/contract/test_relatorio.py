"""F3: Asynchronous Request-Reply (FLX-04, FLX-05, FLX-06, GW-05/06)."""

import time

import pytest
from relatorio import request_report, wait_report

MONTH = ("2026-08-01", "2026-08-31")
ONE_DAY = ("2026-08-01", "2026-08-01")


def finished_report(client, start, end):
    accepted = request_report(client, start, end)
    status, _ = wait_report(client, accepted.headers["location"])
    assert status.status_code == 303
    return client.get(status.headers["location"]).json()


def test_mes_inteiro_e_aceito_em_ate_1s_e_cobre_os_5000_tickets(client, provider):
    started = time.monotonic()
    accepted = request_report(client, *MONTH)
    elapsed = time.monotonic() - started

    assert accepted.status_code == 202 and elapsed <= 1
    assert accepted.headers["location"].startswith("/reports/topics/status/")
    assert accepted.headers["retry-after"] == "5"
    running = client.get(accepted.headers["location"]).json()
    assert running["state"] in ("pending", "running")
    status, _ = wait_report(client, accepted.headers["location"])
    assert status.status_code == 303
    report = client.get(status.headers["location"]).json()
    assert report["total_tickets"] == 5000
    assert sum(topic["count"] for topic in report["topics"]) == 5000
    assert provider.models_called() == ["claude-fake-large"] * 34


@pytest.mark.parametrize("mode", ["error_500", "timeout"])
def test_sem_provider_a_tarefa_falha_com_motivo_em_ate_60s(client, provider, mode):
    provider.fail_all(mode)

    accepted = request_report(client, *MONTH)
    status, elapsed = wait_report(client, accepted.headers["location"])

    assert accepted.status_code == 202 and elapsed <= 60
    assert status.json() == {"state": "failed", "reason": "Modelo indisponível no momento"}
    time.sleep(5)
    settled = len(provider.calls())
    time.sleep(10)
    assert len(provider.calls()) == settled


def test_primario_fora_usa_o_equivalente(client, provider):
    provider.fail("anthropic", "error_500")

    assert finished_report(client, *ONE_DAY)["total_tickets"] == 137
    assert provider.models_called() == ["claude-fake-large"] * 2 + ["gpt-fake-large"]


def test_sem_modelo_large_o_relatorio_sai_com_o_mini(client, provider):
    expected = finished_report(client, *ONE_DAY)
    provider.reset()
    provider.fail_large()

    assert finished_report(client, *ONE_DAY) == expected
    assert provider.models_called()[-1] == "gpt-fake-mini"


def test_periodo_invertido_continua_422(client, provider):
    response = request_report(client, "2026-08-31", "2026-08-01")

    assert (response.status_code, response.json()) == (422, {"detail": "A data inicial é posterior à data final"})


@pytest.mark.parametrize("route", ["/reports/topics/status/nao-existe", "/reports/topics/nao-existe"])
def test_identificador_desconhecido_responde_404(client, route):
    assert client.get(route).status_code == 404
