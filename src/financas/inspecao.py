"""Mostra a estrutura de um arquivo sem revelar os dados, para ajustar os importadores."""

import re
from itertools import groupby
from pathlib import Path

from financas.conversao import simplificar
from financas.importadores import PedirSenha, ler_texto

# Textos que são do banco, não da pessoa. Só eles aparecem como estão.
CAMPOS_CSV = {
    "data", "lancamento", "detalhes", "n° documento", "valor", "tipo lancamento", "saldo",
    "saldo anterior", "saldo do dia", "s a l d o", "entrada", "saida",
    "settlement", "refund", "payout", "withdrawal", "available_money", "bank_transfer",
}
NOME_DE_COLUNA = re.compile(r"[A-Z]+(_[A-Z]+)+")  # RELEASE_DATE

TITULOS = (
    # Banco do Brasil
    r"Lançamentos nesta fatura|Fatura fechada em|Saldo fatura anterior|Compras parceladas|Outros lançamentos|"
    r"Pagamentos/Créditos|Compras nacionais|Compras internacionais|Compras à vista|Encargos|Subtotal|"
    # Mercado Pago
    r"Fechamento da fatura|Emitid[ao] em|Movimentações na fatura|Detalhes de consumo|Consumos de|"
    r"Tarifas e encargos|Multas? por atraso|Juros de mora|Juros do rotativo|IOF d[eo] rotativo|IOF|"
    r"Lançamentos futuros|Pagamento da fatura|Estorno|Crédito|Cartão Visa|Cartão Mastercard|"
    r"Pagamentos e créditos devolvidos|Compra internacional|Linha Digitável|"
    r"Saldo inicial|Saldo final|Entradas|Sa[ií]das|Per[ií]odo|Detalhe dos movimentos|ID da operação|"
    # Os dois
    r"Total da fatura(?: de)?|Total a pagar|Vence em|Vencimento|Parcela(?= \d)|(?:TIT-)?PARC(?= ?\d)|PGTO|SALDO"
)
PALAVRAS = r"Ourocard|Banco do Brasil|Mercado Pago|Descrição|País|(?<=\d )de(?= \d)|BR(?= R\$)|Total|Data|Valor"
TRECHOS_PDF = re.compile(rf"R\$|\b(?:{TITULOS}|{PALAVRAS})(?!\w)", re.IGNORECASE)
# Linhas que interessam: têm título, valor ou data. O resto é texto corrido, como avisos legais.
LINHA_UTIL = re.compile(
    rf"R\$|\d{{2}}[/-]\d{{2}}|\b(?:{TITULOS})(?!\w)|^Total\b|^Data\b|\*{{4}}", re.IGNORECASE
)


def inspecionar(caminho: Path, pedir_senha: PedirSenha | None = None) -> str:
    texto, formato = ler_texto(caminho, pedir_senha)
    linhas = texto.splitlines()
    partes = [f"Formato: {formato}", f"Linhas: {len(linhas)}"]
    if formato == "PDF":
        conteudo = _resumir_pdf(linhas)
    else:
        separador = max(";,\t", key=texto.count)
        partes.append(f"Separador: {separador!r}")
        # Num CSV todas as linhas seguem o mesmo modelo: basta uma de cada formato.
        conteudo = dict.fromkeys(separador.join(map(_esconder_campo, x.split(separador))) for x in linhas)
    return "\n".join([*partes, "", "Conteúdo (letras viram X, números viram 9):", *conteudo])


def _resumir_pdf(linhas: list[str]) -> list[str]:
    """Mantém a ordem, que mostra as seções, e agrupa só as repetições seguidas."""
    resumo = []
    formatos = (_esconder_linha_pdf(x) if LINHA_UTIL.search(x) else None for x in linhas)
    for formato, grupo in groupby(formatos):
        vezes = len(list(grupo))
        if formato is None:
            resumo.append(f"({vezes} linhas de texto corrido)" if vezes > 1 else "(1 linha de texto corrido)")
        else:
            resumo.append(formato if vezes == 1 else f"{formato}  ({vezes} vezes)")
    return resumo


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
