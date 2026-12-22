"""Ferramentas compartilhadas pelos testes que usam o app como uma pessoa usaria.

O script começa a rodar assim que é importado. Por isso, os testes o executam
como um processo separado e enviam o que o usuário digitaria.
"""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


class App:
    def __init__(self, pasta: Path):
        self.pasta = pasta  # vazia a cada teste: um não interfere no outro

    def executar(self, *entradas: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(RAIZ / "financas_pessoais.py")],
            input="".join(f"{e}\n" for e in entradas),
            cwd=self.pasta,
            env={**os.environ, "PYTHONUTF8": "1"},  # acentos iguais no macOS e no Windows
            encoding="utf-8",
            capture_output=True,
            timeout=30,  # evita que um loop infinito trave os testes
        )

    def usar(self, *entradas: str) -> str:
        """Abre o banco `teste` em junho de 2026, envia as entradas e encerra."""
        r = self.executar("teste", "2026-06", *entradas, "5")
        assert r.returncode == 0, r.stderr
        # Se as entradas acabarem antes da opção 5, o app ficou preso em alguma pergunta.
        assert "Programa encerrado." not in r.stdout, r.stdout
        return r.stdout

    def linhas(self, tabela: str) -> list[tuple]:
        conexao = sqlite3.connect(self.pasta / "teste.db")
        try:
            return conexao.execute(f"SELECT descricao, valor, mes FROM {tabela} ORDER BY id").fetchall()
        finally:
            conexao.close()

    def sql(self, comando: str) -> None:
        conexao = sqlite3.connect(self.pasta / "teste.db")
        try:
            conexao.execute(comando)
            conexao.commit()
        finally:
            conexao.close()


@pytest.fixture
def app(tmp_path) -> App:
    return App(tmp_path)
