"""Sobe o proxy LiteLLM e cria as chaves virtuais, sem passo manual e de forma idempotente."""

import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "http://127.0.0.1:4000"
READY_FILE = Path("/tmp/keys-ready")
STARTUP_LIMIT_SECONDS = 300


def keys() -> list[dict]:
    """Chaves a criar. Os limites de cada uma ficam aqui, versionados (ADR 0006)."""
    return [
        # Teto mensal de gasto com IA (ADR 0001). Sem limite de requisições: o relatório usa dezenas por pedido.
        {"key": os.environ["GATEWAY_API_KEY"], "key_alias": "helpdesk-app",
         "max_budget": 50, "budget_duration": "30d"},
        # Chaves só para o roteiro de governança; `spend: 0` zera o gasto a cada reinício do gateway.
        {"key": os.environ["DEMO_BUDGET_KEY"], "key_alias": "demo-orcamento",
         "max_budget": 0.000001, "spend": 0},
        {"key": os.environ["DEMO_RPM_KEY"], "key_alias": "demo-limite", "rpm_limit": 2},
    ]


def call(path: str, body: dict | None = None) -> None:
    request = urllib.request.Request(
        BASE_URL + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {os.environ['LITELLM_MASTER_KEY']}",
                 "Content-Type": "application/json"},
    )
    urllib.request.urlopen(request, timeout=30).close()


def wait_for_proxy(proxy: subprocess.Popen) -> None:
    deadline = time.monotonic() + STARTUP_LIMIT_SECONDS
    while time.monotonic() < deadline:
        if proxy.poll() is not None:
            sys.exit(f"o proxy encerrou na subida com código {proxy.returncode}")
        try:
            call("/health/liveliness")
            return
        except OSError:
            time.sleep(1)
    sys.exit("o proxy não respondeu a tempo")


def ensure_key(key: dict) -> None:
    try:
        call("/key/generate", key)
    except urllib.error.HTTPError:
        # A chave já existe (reinício do gateway): reaplica os limites versionados.
        call("/key/update", key)
    print(f"chave pronta: {key['key_alias']}", flush=True)


def main() -> None:
    READY_FILE.unlink(missing_ok=True)
    proxy = subprocess.Popen(["litellm", "--config", "/etc/gateway/config.yaml", "--port", "4000"])
    signal.signal(signal.SIGTERM, lambda *_: proxy.terminate())
    wait_for_proxy(proxy)
    for key in keys():
        ensure_key(key)
    READY_FILE.touch()
    sys.exit(proxy.wait())


if __name__ == "__main__":
    main()
