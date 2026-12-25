"""Leitura de um stream SSE, carimbando o instante de chegada de cada evento."""

import json
import time

import httpx


def read_events(client: httpx.Client, route: str, body: dict) -> tuple[httpx.Response, list, float]:
    """Devolve a resposta, os eventos como (instante, nome, dados) e a duração total."""
    events, name = [], "message"
    started = time.monotonic()
    with client.stream("POST", route, json=body) as response:
        if not response.headers["content-type"].startswith("text/event-stream"):
            response.read()
            return response, events, time.monotonic() - started
        for line in response.iter_lines():
            if line.startswith("event:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                events.append((time.monotonic() - started, name, json.loads(line[5:])))
                name = "message"
    return response, events, time.monotonic() - started


def text_of(events: list) -> str:
    return "".join(data["chunk"] for _, name, data in events if name == "message")
