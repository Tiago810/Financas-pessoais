"""Mostra a estrutura de um arquivo sem revelar os dados, para ajustar os importadores."""

import re
from pathlib import Path

from financas.conversao import simplificar
from financas.importadores import PedirSenha, ler_texto

MAXIMO_DE_FORMATOS = 60

# Textos que são do banco, não da pessoa. Só eles aparecem como estão.
CAMPOS_CSV = {
    "data", "lancamento", "detalhes", "no documento", "valor", "tipo lancamento", "saldo",
    "saldo anterior", "saldo do dia", "s a l d o", "entrada", "saida",
    "settlement", "refund", "payout", "withdrawal", "available_money", "bank_transfer",
}
NOME_DE_COLUNA = re.compile(r"[A-Z]+(_[A-Z]+)+")  # RELEASE_DATE
TRECHOS_PDF = re.compile(
    r"R\$|\b(?:"
    r"Ourocard|Banco do Brasil|Mercado Pago|Lançamentos nesta fatura|Fatura fechada em|Total da Fatura|"
    r"SALDO FATURA ANTERIOR|Compras parceladas|Outros lançamentos|Pagamentos/Créditos|Descrição|País|"
    r"Fechamento da fatura|Vence em|Vencimento|Movimentações na fatura|Detalhes de consumo|Total a pagar|"
    r"Lançamentos futuros|Pagamento da fatura|Estorno|Linha Digitável|"
    r"Parcela(?= \d)|(?<=\d )de(?= \d)|(?:TIT-)?PARC(?= ?\d)|PGTO|BR(?= R\$)|Total|Data|Valor"
    r")(?!\w)",
    re.IGNORECASE,
)


def inspecionar(caminho: Path, pedir_senha: PedirSenha | None = None) -> str:
    texto, formato = ler_texto(caminho, pedir_senha)
    linhas = texto.splitlines()
    partes = [f"Formato: {formato}", f"Linhas: {len(linhas)}"]
    if formato == "PDF":
        escondidas = [_esconder_linha_pdf(linha) for linha in linhas]
    else:
        separador = max(";,\t", key=texto.count)
        partes.append(f"Separador: {separador!r}")
        escondidas = [separador.join(map(_esconder_campo, linha.split(separador))) for linha in linhas]
    formatos = list(dict.fromkeys(escondidas))
    partes += [
        "",
        "Conteúdo (letras viram X, números viram 9, linhas de mesmo formato aparecem uma vez):",
        *formatos[:MAXIMO_DE_FORMATOS],
    ]
    if len(formatos) > MAXIMO_DE_FORMATOS:
        partes.append(f"... e mais {len(formatos) - MAXIMO_DE_FORMATOS} formatos")
    return "\n".join(partes)


def _esconder(texto: str) -> str:
    return "".join("9" if c.isnumeric() else "X" if c.isalpha() else c for c in texto)


def _esconder_campo(campo: str) -> str:
    conteudo = campo.strip().strip('"').strip()
    if simplificar(conteudo) in CAMPOS_CSV or NOME_DE_COLUNA.fullmatch(conteudo):
        return campo
    return _esconder(campo)


def _esconder_linha_pdf(linha: str) -> str:
    resultado, fim = [], 0
    for trecho in TRECHOS_PDF.finditer(linha):
        resultado += [_esconder(linha[fim:trecho.start()]), trecho[0]]
        fim = trecho.end()
    return "".join([*resultado, _esconder(linha[fim:])])
