"""Registra o comportamento atual do app, antes de qualquer correção.

O script começa a rodar assim que é importado. Por isso, os testes o executam
como um processo separado e enviam o que o usuário digitaria.
"""

import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# banco, mês, (2) rendimentos > (1) adicionar, (3) despesas > (1) adicionar
LANCAMENTOS = ("teste", "2026-06", "2", "1", "Salário,2500", "3", "1", "Aluguel,1000")


def executar(pasta: Path, *entradas: str) -> subprocess.CompletedProcess:
    """Roda o app dentro de `pasta`, para o banco de teste ficar fora do projeto."""
    return subprocess.run(
        [sys.executable, str(RAIZ / "financas_pessoais.py")],
        input="\n".join(entradas) + "\n",
        cwd=pasta,
        env={**os.environ, "PYTHONUTF8": "1"},  # acentos iguais no macOS e no Windows
        encoding="utf-8",
        capture_output=True,
        timeout=30,  # evita que um loop infinito trave os testes
    )


def test_registra_e_calcula_balanco(tmp_path):
    r = executar(tmp_path, *LANCAMENTOS, "1", "5")

    assert r.returncode == 0, r.stderr
    assert "Salário: R$2500.00" in r.stdout
    assert "Balanço final: R$1500.00" in r.stdout


def test_dados_continuam_apos_reabrir(tmp_path):
    executar(tmp_path, *LANCAMENTOS, "5")

    r = executar(tmp_path, "teste", "2026-06", "1", "5")

    assert r.returncode == 0, r.stderr
    assert "Balanço final: R$1500.00" in r.stdout
