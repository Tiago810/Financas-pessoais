"""Mostra a estrutura de um arquivo sem revelar os dados, para ajustar os importadores."""

import re
from pathlib import Path

from financas.conversao import simplificar
from financas.importadores import decodificar

MAXIMO_DE_FORMATOS = 25

# Textos que são do banco, não da pessoa. Só eles aparecem como estão.
CONHECIDOS = {
    "data", "lancamento", "detalhes", "no documento", "valor", "tipo lancamento", "saldo",
    "saldo anterior", "saldo do dia", "s a l d o", "entrada", "saida",
    "settlement", "refund", "payout", "withdrawal", "available_money", "bank_transfer",
}
NOME_DE_COLUNA = re.compile(r"[A-Z]+(_[A-Z]+)+")  # RELEASE_DATE


def inspecionar(caminho: Path) -> str:
    texto, codificacao = decodificar(caminho.read_bytes())
    linhas = texto.splitlines()
    separador = max(";,\t", key=texto.count)
    formatos = list(dict.fromkeys(_esconder(linha, separador) for linha in linhas))
    partes = [
        f"Codificação: {codificacao}",
        f"Separador: {separador!r}",
        f"Linhas: {len(linhas)}",
        "",
        "Conteúdo (letras viram X, números viram 9, linhas de mesmo formato aparecem uma vez):",
        *formatos[:MAXIMO_DE_FORMATOS],
    ]
    if len(formatos) > MAXIMO_DE_FORMATOS:
        partes.append(f"... e mais {len(formatos) - MAXIMO_DE_FORMATOS} formatos")
    return "\n".join(partes)


def _esconder(linha: str, separador: str) -> str:
    return separador.join(_esconder_campo(campo) for campo in linha.split(separador))


def _esconder_campo(campo: str) -> str:
    conteudo = campo.strip().strip('"').strip()
    if simplificar(conteudo) in CONHECIDOS or NOME_DE_COLUNA.fullmatch(conteudo):
        return campo
    return "".join("9" if c.isnumeric() else "X" if c.isalpha() else c for c in campo)
