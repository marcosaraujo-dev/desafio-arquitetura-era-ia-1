"""Consumo do relatório assíncrono: pede, acompanha o status e busca o resultado."""

import time

import httpx

ROUTE = "/reports/topics"


def request_report(client: httpx.Client, start: str, end: str) -> httpx.Response:
    return client.post(ROUTE, json={"start": start, "end": end})


def wait_report(client: httpx.Client, location: str, limit: float = 120) -> tuple[httpx.Response, float]:
    """Acompanha o status até sair de pending/running. Devolve a última resposta e o tempo."""
    started = time.monotonic()
    while time.monotonic() - started < limit:
        response = client.get(location, follow_redirects=False)
        if response.status_code != 200 or response.json()["state"] == "failed":
            return response, time.monotonic() - started
        time.sleep(1)
    raise AssertionError(f"relatório não terminou em {limit}s: {response.text}")
