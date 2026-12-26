"""F2: streaming SSE (FLX-02, FLX-03, FLX-07, GW-05/06)."""

from conftest import TICKET
from sse import read_events, text_of

ROUTE = "/tickets/reply-suggestion"
END = ("end", {"ticket_id": "TK-00042"})
INTERRUPTED = ("error", {"ticket_id": "TK-00042", "message": "A geração foi interrompida"})


def last(events):
    return events[-1][1], events[-1][2]


def test_primeiro_texto_em_ate_1_5s_e_antes_da_metade_do_total(client, provider):
    response, events, total = read_events(client, ROUTE, TICKET)

    first_at, _, first = events[0]
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert first["chunk"] and first_at <= 1.5 and first_at < total / 2
    assert last(events) == END
    assert len(text_of(events)) > 2000


def test_erro_no_meio_do_stream_vira_evento_error_sem_emendar_outra_resposta(client, provider):
    provider.fail("anthropic", "midstream_error")

    response, events, _ = read_events(client, ROUTE, TICKET)

    assert response.status_code == 200
    assert 0 < len(text_of(events)) < 1000
    assert last(events) == INTERRUPTED
    assert provider.models_called() == ["claude-fake-large"]


def test_primario_fora_usa_o_equivalente(client, provider):
    provider.fail("anthropic", "error_500")

    response, events, _ = read_events(client, ROUTE, TICKET)

    assert response.status_code == 200 and last(events) == END
    assert provider.models_called() == ["claude-fake-large"] * 2 + ["gpt-fake-large"]


def test_primario_lento_demais_cai_para_o_equivalente_em_ate_15s(client, provider):
    provider.fail_model("claude-fake-large", "slow")

    response, events, _ = read_events(client, ROUTE, TICKET)

    assert response.status_code == 200 and events[0][0] <= 15 and last(events) == END
    assert provider.models_called() == ["claude-fake-large", "gpt-fake-large"]


def test_sem_modelo_large_responde_em_stream_com_o_mini(client, provider):
    provider.fail_large()

    response, events, _ = read_events(client, ROUTE, TICKET)

    assert response.status_code == 200 and last(events) == END
    assert 500 < len(text_of(events)) < 1500
    assert provider.models_called()[-1] == "gpt-fake-mini"


def test_provider_travado_sem_nenhum_destino_responde_503_em_ate_15s(client, provider):
    provider.fail_all("timeout")

    response, events, total = read_events(client, ROUTE, TICKET)

    assert (response.status_code, events) == (503, [])
    assert response.json() == {"detail": "Modelo indisponível no momento"}
    assert total <= 15
    assert provider.models_called() == ["claude-fake-large", "gpt-fake-large", "gpt-fake-mini"]


def test_todos_os_destinos_com_erro_respeitam_o_maximo_de_tentativas(client, provider):
    provider.fail_all("error_500")

    response, _, _ = read_events(client, ROUTE, TICKET)

    assert response.status_code == 503
    assert provider.models_called() == (
        ["claude-fake-large"] * 2 + ["gpt-fake-large"] * 2 + ["gpt-fake-mini"] * 2)


def test_fallback_travado_depois_de_abrir_o_stream_cai_para_o_mini(client, provider):
    provider.fail_model("claude-fake-large", "error_500")
    provider.fail_model("gpt-fake-large", "slow")

    response, events, _ = read_events(client, ROUTE, TICKET)

    assert response.status_code == 200 and events[0][0] <= 15 and last(events) == END
    assert provider.models_called() == (
        ["claude-fake-large"] * 2 + ["gpt-fake-large", "gpt-fake-mini"])
