"""Compara os modelos large e mini chamando o provider-fake por HTTP (evidência do ADR 0005).

Uso, com o compose no ar: python docs/evidencias/comparar_modelos.py
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor
import sys
from pathlib import Path

import httpx

URL = "http://localhost:8090/openai/v1/chat/completions"
HEADERS = {"Authorization": f"Bearer {os.environ.get('FAKE_OPENAI_KEY', 'sk-fake-openai-0001')}"}
SAMPLE = 200
TICKETS = Path(__file__).resolve().parents[2] / "data" / "tickets.jsonl"


def ask(size: str, task: str, content: str) -> str:
    body = {"model": f"gpt-fake-{size}",
            "messages": [{"role": "user", "content": f"TASK: {task}\n{content}"}]}
    response = httpx.post(URL, json=body, headers=HEADERS, timeout=120)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def both(task: str, content: str) -> tuple[str, str]:
    return ask("large", task, content), ask("mini", task, content)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    lines = TICKETS.read_text(encoding="utf-8").splitlines()
    tickets = [json.loads(line) for line in lines]
    sample = tickets[:SAMPLE]
    with ThreadPoolExecutor(max_workers=20) as pool:
        classify = list(pool.map(lambda t: both("classify", t["text"]), sample))
        extract = list(pool.map(lambda t: both("extract", t["text"]), sample))

    print(f"classify: {sum(a != b for a, b in classify)} respostas diferentes em {SAMPLE}")
    pairs = [(json.loads(a), json.loads(b)) for a, b in extract]
    for field in ("order_number", "product"):
        print(f"extract.{field}: {sum(a[field] != b[field] for a, b in pairs)} diferentes em {SAMPLE}")
    wrong = next(i for i, (a, b) in enumerate(pairs) if a["order_number"] != b["order_number"])
    print(f"  exemplo {sample[wrong]['id']}: large={pairs[wrong][0]} mini={pairs[wrong][1]}")

    large, mini = both("suggest", tickets[0]["text"])
    print(f"suggest: large={len(large)} caracteres, mini={len(mini)} caracteres")
    batch = "\n".join(f"[{t['id']}] {t['text']}" for t in tickets[:150])
    large, mini = both("topics", batch)
    print(f"topics (lote de 150): saída idêntica = {large == mini}")


if __name__ == "__main__":
    main()
