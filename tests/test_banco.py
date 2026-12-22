"""Gravação e leitura no SQLite."""

import sqlite3
from dataclasses import replace
from datetime import date

import pytest

from financas import banco
from financas.regras import Transacao

ALUGUEL = Transacao(
    conta="manual", data=date(2026, 6, 5), mes_referencia="2026-06",
    descricao="Aluguel", valor_centavos=-100000, tipo="despesa",
)


@pytest.fixture
def conexao(tmp_path):
    conexao = banco.abrir(tmp_path / "financas.db")
    yield conexao
    conexao.close()


def test_grava_e_le_a_mesma_transacao(conexao):
    id_ = banco.inserir(conexao, ALUGUEL)
    assert banco.listar(conexao, "2026-06") == [replace(ALUGUEL, id=id_)]


def test_lista_filtra_por_mes_e_tipo(conexao):
    banco.inserir(conexao, ALUGUEL)
    assert banco.listar(conexao, "2026-07") == []
    assert banco.listar(conexao, "2026-06", tipo="receita") == []
    assert len(banco.listar(conexao, "2026-06", tipo="despesa")) == 1


def test_lista_em_ordem_de_data(conexao):
    banco.inserir(conexao, replace(ALUGUEL, data=date(2026, 6, 20), descricao="Depois"))
    banco.inserir(conexao, replace(ALUGUEL, data=date(2026, 6, 1), descricao="Antes"))
    assert [t.descricao for t in banco.listar(conexao, "2026-06")] == ["Antes", "Depois"]


def test_atualiza_so_a_transacao_escolhida(conexao):
    primeiro = banco.inserir(conexao, ALUGUEL)
    banco.inserir(conexao, ALUGUEL)
    banco.atualizar(conexao, replace(ALUGUEL, id=primeiro, valor_centavos=-120000))
    assert [t.valor_centavos for t in banco.listar(conexao, "2026-06")] == [-120000, -100000]


def test_exclui_so_a_transacao_escolhida(conexao):
    primeiro = banco.inserir(conexao, ALUGUEL)
    segundo = banco.inserir(conexao, ALUGUEL)
    banco.excluir(conexao, primeiro)
    assert [t.id for t in banco.listar(conexao, "2026-06")] == [segundo]


def test_reabrir_mantem_os_dados(tmp_path):
    for _ in range(2):
        conexao = banco.abrir(tmp_path / "financas.db")
        banco.inserir(conexao, ALUGUEL)
        conexao.close()
    conexao = banco.abrir(tmp_path / "financas.db")
    assert len(banco.listar(conexao, "2026-06")) == 2
    conexao.close()


def test_cria_a_pasta_dos_dados(tmp_path):
    banco.abrir(tmp_path / "nova" / "pasta" / "financas.db").close()
    assert (tmp_path / "nova" / "pasta" / "financas.db").exists()


@pytest.mark.parametrize(
    "invalida",
    [{"tipo": "outro"}, {"valor_centavos": 0}, {"valor_centavos": "abc"}, {"mes_referencia": "2026-6"}],
)
def test_o_banco_recusa_dados_invalidos(conexao, invalida):
    """Última barreira: vale mesmo se um importador tiver um erro."""
    with pytest.raises(sqlite3.IntegrityError):
        banco.inserir(conexao, replace(ALUGUEL, **invalida))


def test_chave_repetida_e_recusada_mas_lancamentos_manuais_podem_repetir(conexao):
    banco.inserir(conexao, ALUGUEL)
    banco.inserir(conexao, ALUGUEL)
    banco.inserir(conexao, replace(ALUGUEL, conta="bb_conta", chave="abc"))
    with pytest.raises(sqlite3.IntegrityError):
        banco.inserir(conexao, replace(ALUGUEL, conta="bb_conta", chave="abc"))


def test_recusa_banco_de_versao_mais_nova(tmp_path):
    caminho = tmp_path / "financas.db"
    conexao = banco.abrir(caminho)
    conexao.execute("PRAGMA user_version = 99")
    conexao.close()
    with pytest.raises(sqlite3.DatabaseError, match="versão mais nova"):
        banco.abrir(caminho)
