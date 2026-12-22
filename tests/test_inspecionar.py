"""A saída precisa mostrar a estrutura sem revelar os dados."""

from pathlib import Path

import pytest

from financas.inspecao import inspecionar

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


@pytest.mark.parametrize("nome", ["bb_conta.csv", "mp_conta_antigo.csv", "mp_conta_novo.csv"])
def test_nao_revela_nomes_nem_numeros(nome):
    saida = inspecionar(EXEMPLOS / nome)
    for segredo in ("FULANO", "EXEMPLO", "PADARIA", "MERCADO", "1.200", "1234", "2026", "61001"):
        assert segredo not in saida.split("Conteúdo")[1]


def test_mostra_cabecalho_e_formatos():
    saida = inspecionar(EXEMPLOS / "bb_conta.csv")
    assert "Windows-1252" in saida
    assert "Tipo Lançamento" in saida
    assert "Saldo Anterior" in saida
    assert '"99/99/9999"' in saida
    assert '"-9.999,99"' in saida


def test_mantem_nomes_de_colunas_desconhecidas(tmp_path):
    caminho = tmp_path / "novo.csv"
    caminho.write_text("SETTLEMENT_DATE;COLUNA_NOVA;REAL_AMOUNT\n2026-07-01;Fulano;1.00\n", encoding="utf-8")
    saida = inspecionar(caminho)
    assert "COLUNA_NOVA" in saida
    assert "Fulano" not in saida


def test_acentos_tambem_sao_escondidos(tmp_path):
    caminho = tmp_path / "x.csv"
    caminho.write_text("José Ávila;ção\n", encoding="utf-8")
    assert "XXXX XXXXX;XXX" in inspecionar(caminho)
