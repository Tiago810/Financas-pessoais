"""Garante que extratos e bancos de dados reais não entram no Git."""

import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

REAIS = [
    "financas.db",
    "extrato.csv",
    "EXTRATO.CSV",
    "fatura.pdf",
    "Fatura.PDF",
    "conta.ofx",
    "conta.xlsx",
    "notebooks/analise.ipynb",
    "dados/2026/extrato.csv",
]
EXEMPLOS = ["exemplos/extrato.csv", "exemplos/mp/fatura.pdf"]


def ignorado(caminho: str) -> bool:
    """Pergunta ao próprio Git; o arquivo não precisa existir."""
    r = subprocess.run(
        # ignorecase=false: a regra precisa valer mesmo onde maiúsculas importam
        ["git", "-c", "core.ignorecase=false", "check-ignore", "-q", "--no-index", caminho],
        cwd=RAIZ,
    )
    assert r.returncode in (0, 1), "o git check-ignore falhou"
    return r.returncode == 0


@pytest.mark.parametrize("caminho", REAIS)
def test_dados_reais_sao_ignorados(caminho):
    assert ignorado(caminho)


@pytest.mark.parametrize("caminho", EXEMPLOS)
def test_exemplos_sao_versionados(caminho):
    assert not ignorado(caminho)
