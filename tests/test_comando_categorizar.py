"""Comando `financas categorizar` e as categorias no resto do app."""

import sqlite3
from pathlib import Path

import pytest

from financas.categorias import DESPESAS

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


def numero(categoria):
    return str(DESPESAS.index(categoria) + 1)


def categorias(app):
    conexao = sqlite3.connect(app.banco)
    try:
        return dict(conexao.execute("SELECT descricao_original, categoria FROM transacoes ORDER BY id").fetchall())
    finally:
        conexao.close()


def origens(app):
    conexao = sqlite3.connect(app.banco)
    try:
        return [x for (x,) in conexao.execute("SELECT categoria_origem FROM transacoes ORDER BY id")]
    finally:
        conexao.close()


@pytest.fixture
def importado(app):
    r = app.executar("s", argumentos=("importar", str(EXEMPLOS / "mp_cartao.pdf")))
    assert r.returncode == 0, r.stderr
    app.saida_da_importacao = r.stdout
    return app


def test_importar_ja_categoriza(importado):
    assert "4 lançamentos categorizados automaticamente" in importado.saida_da_importacao
    assert "uv run financas categorizar" in importado.saida_da_importacao
    assert categorias(importado)["Juros do rotativo"] == "encargos"


def test_categorizar_pergunta_por_estabelecimento(importado):
    # do maior para o menor: serviço (35), loja*exemplo (40 - ...), curso (30), celular (30), ...
    r = importado.executar(*[numero("compras")] * 10, argumentos=("categorizar",))
    assert r.returncode == 0, r.stderr
    assert "Tudo categorizado" in r.stdout
    assert None not in {c for d, c in categorias(importado).items() if not d.startswith("Pagamento")}


def test_enter_pula_e_zero_encerra(importado):
    r = importado.executar("", numero("lazer"), "0", argumentos=("categorizar",))
    assert r.returncode == 0, r.stderr
    assert list(categorias(importado).values()).count("lazer") == 1
    assert origens(importado).count("manual") == 1


def test_categoria_invalida_pergunta_de_novo(importado):
    r = importado.executar("abc", "99", "0", argumentos=("categorizar",))
    assert r.stdout.count("Opção inválida") == 2


def test_categorizar_sem_pendencias(app):
    r = app.executar(argumentos=("categorizar",))
    assert r.returncode == 0, r.stderr
    assert "Tudo categorizado" in r.stdout


def test_balanco_mostra_despesas_por_categoria(importado):
    saida = importado.executar("2026-12", "1", "6").stdout
    resumo = saida.split("Despesas por categoria:")[1]
    assert "encargos: R$ 17,50" in resumo
    assert "sem categoria: R$ 128,00" in resumo


def test_alterar_corrige_a_categoria(app):
    app.usar("3", "1", "Mercado Exemplo", "50", "5")
    app.usar("3", "2", "1", "", "", "", numero("lazer"))
    assert categorias(app) == {"Mercado Exemplo": "lazer"}
    assert origens(app) == ["manual"]


def test_alterar_sem_mexer_na_categoria_mantem_a_origem(app):
    """Só confirmar outros dados não transforma um palpite automático em exemplo."""
    app.usar("3", "1", "Mercado Exemplo", "50", "5")
    app.usar("3", "2", "1", "", "60", "", "")
    assert origens(app) == ["regra"]


def test_lancamento_manual_tambem_e_categorizado(app):
    app.usar("3", "1", "Uber", "20", "5")
    assert categorias(app) == {"Uber": "transporte"}
