"""Ferramentas compartilhadas pelos testes."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest


class App:
    """Usa o app como uma pessoa usaria: abre o programa e digita as respostas."""

    def __init__(self, pasta: Path):
        self.pasta = pasta  # vazia a cada teste: um não interfere no outro
        self.banco = pasta / "financas.db"

    def executar(self, *entradas: str, argumentos: tuple[str, ...] = ()) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "financas", *argumentos],
            input="".join(f"{e}\n" for e in entradas),
            # PYTHONUTF8 deixa os acentos iguais no macOS e no Windows
            env={**os.environ, "PYTHONUTF8": "1", "FINANCAS_PASTA": str(self.pasta)},
            encoding="utf-8",
            capture_output=True,
            timeout=30,  # evita que um loop infinito trave os testes
        )

    def usar(self, *entradas: str) -> str:
        """Abre o app em junho de 2026, envia as entradas e encerra."""
        r = self.executar("2026-06", *entradas, "6")
        assert r.returncode == 0, r.stderr
        # Se as entradas acabarem antes da opção 6, o app ficou preso em alguma pergunta.
        assert "Programa encerrado." not in r.stdout, r.stdout
        return r.stdout

    def linhas(self) -> list[tuple]:
        conexao = sqlite3.connect(self.banco)
        try:
            return conexao.execute(
                "SELECT tipo, descricao_original, valor_centavos, data, mes_referencia FROM transacoes ORDER BY id"
            ).fetchall()
        finally:
            conexao.close()


@pytest.fixture
def app(tmp_path) -> App:
    return App(tmp_path)
