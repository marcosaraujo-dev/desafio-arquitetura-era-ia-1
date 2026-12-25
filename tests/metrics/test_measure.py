"""Testes da régua: resolução de imports, abstração e o cálculo à mão da v1."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "metrics"))

from measure import HEADER, measure, write_csv  # noqa: E402

# (ca, ce, i, a, d) calculados à mão a partir dos imports do app/ do repositório base.
ORACULO_V1 = {
    "classification": (1, 3, 0.75, 0, 0.25),
    "config": (6, 0, 0, 0, 1),
    "extraction": (1, 3, 0.75, 0, 0.25),
    "llm": (4, 1, 0.2, 0, 0.8),
    "main": (0, 5, 1, 0, 0),
    "report": (1, 4, 0.8, 0, 0.2),
    "schemas": (5, 0, 0, 0, 1),
    "suggestion": (1, 3, 0.75, 0, 0.25),
    "tickets": (1, 1, 0.5, 0, 0.5),
}


@pytest.fixture
def pacote(tmp_path):
    arquivos = {
        "pkg/__init__.py": "from .main import app",
        "pkg/ports.py": "import typing\nclass Porta(typing.Protocol[int]): pass",
        "pkg/types.py": "class A: pass\nclass B(ValueError): pass",
        "pkg/base.py": "import abc\nclass Base(abc.ABC): pass\nclass Concreta: pass",
        "pkg/main.py": "import json\nimport pkg.types\nfrom pkg import base\nfrom .adapters import gateway\n",
        "pkg/adapters/__init__.py": "",
        "pkg/adapters/gateway.py": "from ..ports import Porta\nfrom .. import types\nfrom .other import x\n",
        "pkg/adapters/other.py": "x = 1\nfrom pkg.ports import Porta\nfrom pkg import inexistente\n",
    }
    for nome, conteudo in arquivos.items():
        destino = tmp_path / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8")
    return tmp_path / "pkg"


def test_componentes_usam_caminho_com_pontos_e_ignoram_init(pacote):
    nomes = [m.component for m in measure(pacote)]

    assert nomes == ["adapters.gateway", "adapters.other", "base", "main", "ports", "types"]


def test_resolve_todas_as_formas_de_import(pacote):
    por_nome = {m.component: m for m in measure(pacote)}

    assert (por_nome["main"].ce, por_nome["main"].ca) == (3, 0)
    assert (por_nome["adapters.gateway"].ce, por_nome["adapters.gateway"].ca) == (3, 1)
    assert (por_nome["adapters.other"].ce, por_nome["adapters.other"].ca) == (1, 1)
    assert (por_nome["ports"].ce, por_nome["ports"].ca) == (0, 2)


def test_abstracao_conta_protocol_e_abc_sobre_o_total(pacote):
    por_nome = {m.component: m for m in measure(pacote)}

    assert por_nome["ports"].a == 1
    assert por_nome["base"].a == 0.5
    assert por_nome["types"].a == 0
    assert por_nome["main"].a == 0


def test_csv_tem_o_cabecalho_exato(pacote, tmp_path):
    destino = tmp_path / "saida.csv"

    write_csv(measure(pacote), destino)

    assert destino.read_bytes().split(b"\n")[0].decode() == ",".join(HEADER)


def test_v1_bate_com_o_calculo_a_mao(tmp_path):
    arquivos = subprocess.run(
        ["git", "ls-tree", "--name-only", "v1-coupled", "app/helpdesk/"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.split()
    pacote = tmp_path / "helpdesk"
    pacote.mkdir()
    for caminho in arquivos:
        conteudo = subprocess.run(
            ["git", "show", f"v1-coupled:{caminho}"], cwd=ROOT, check=True, capture_output=True
        ).stdout
        (pacote / Path(caminho).name).write_bytes(conteudo)

    medido = {m.component: tuple(m[1:]) for m in measure(pacote)}

    assert medido == ORACULO_V1
