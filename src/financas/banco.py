"""Gravação e leitura no SQLite. É o único módulo que conhece SQL."""

import sqlite3
from datetime import date
from pathlib import Path

from financas.regras import Transacao

VERSAO = 1  # aumenta quando a estrutura das tabelas mudar

# STRICT: o SQLite recusa texto em coluna de número, em vez de aceitar em silêncio.
ESTRUTURA = """
BEGIN;
CREATE TABLE importacoes (
    id INTEGER PRIMARY KEY,
    arquivo TEXT NOT NULL,
    hash TEXT NOT NULL UNIQUE,
    conta TEXT NOT NULL,
    data_inicial TEXT,
    data_final TEXT,
    total_declarado_centavos INTEGER,
    total_lido_centavos INTEGER NOT NULL,
    importado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) STRICT;
CREATE TABLE transacoes (
    id INTEGER PRIMARY KEY,
    conta TEXT NOT NULL,
    data TEXT NOT NULL CHECK (data GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    mes_referencia TEXT NOT NULL CHECK (mes_referencia GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    descricao_original TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos <> 0),
    tipo TEXT NOT NULL CHECK (tipo IN ('receita', 'despesa', 'transferencia')),
    categoria TEXT,
    categoria_origem TEXT CHECK (categoria_origem IN ('regra', 'manual', 'modelo')),
    parcela INTEGER,
    total_parcelas INTEGER,
    importacao_id INTEGER REFERENCES importacoes (id),
    chave TEXT UNIQUE
) STRICT;
CREATE INDEX transacoes_por_mes ON transacoes (mes_referencia, tipo);
PRAGMA user_version = 1;
COMMIT;
"""

COLUNAS = (
    "conta, data, mes_referencia, descricao_original, valor_centavos, tipo, categoria, "
    "categoria_origem, parcela, total_parcelas, importacao_id, chave"
)


def abrir(caminho: Path) -> sqlite3.Connection:
    """Abre o banco e cria a pasta e as tabelas na primeira vez."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho)
    try:
        conexao.execute("PRAGMA foreign_keys = ON")
        versao = conexao.execute("PRAGMA user_version").fetchone()[0]
        if versao > VERSAO:
            raise sqlite3.DatabaseError("o banco foi criado por uma versão mais nova do app")
        if versao == 0:
            conexao.executescript(ESTRUTURA)
    except BaseException:
        conexao.close()
        raise
    return conexao


def _para_linha(t: Transacao) -> tuple:
    return (
        t.conta, t.data.isoformat(), t.mes_referencia, t.descricao, t.valor_centavos, t.tipo, t.categoria,
        t.categoria_origem, t.parcela, t.total_parcelas, t.importacao_id, t.chave,
    )


def _da_linha(linha: tuple) -> Transacao:
    id_, conta, data, *resto = linha
    return Transacao(conta, date.fromisoformat(data), *resto, id=id_)


# `with conexao` confirma a gravação no fim ou desfaz tudo se houver erro.

def inserir(conexao: sqlite3.Connection, transacao: Transacao) -> int:
    with conexao:
        cursor = conexao.execute(
            f"INSERT INTO transacoes ({COLUNAS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            _para_linha(transacao),
        )
    return cursor.lastrowid


def atualizar(conexao: sqlite3.Connection, transacao: Transacao) -> None:
    with conexao:
        conexao.execute(
            f"UPDATE transacoes SET ({COLUNAS}) = (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) WHERE id = ?",
            (*_para_linha(transacao), transacao.id),
        )


def excluir(conexao: sqlite3.Connection, id_: int) -> None:
    with conexao:
        conexao.execute("DELETE FROM transacoes WHERE id = ?", (id_,))


def listar(conexao: sqlite3.Connection, mes: str, tipo: str | None = None) -> list[Transacao]:
    linhas = conexao.execute(
        f"""
        SELECT id, {COLUNAS} FROM transacoes
        WHERE mes_referencia = :mes AND (:tipo IS NULL OR tipo = :tipo)
        ORDER BY data, id
        """,
        {"mes": mes, "tipo": tipo},
    )
    return [_da_linha(linha) for linha in linhas]
