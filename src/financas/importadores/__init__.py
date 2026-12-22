"""Leitura dos arquivos dos bancos. Para um formato novo, crie um módulo e inclua-o na lista."""

from pathlib import Path

from financas.conversao import formatar_centavos
from financas.importadores import bb_conta, mercado_pago_conta
from financas.importadores.base import ErroDeLeitura, Extrato, Lancamento

__all__ = ["ErroDeLeitura", "Extrato", "Lancamento", "decodificar", "ler_arquivo"]

IMPORTADORES = (mercado_pago_conta, bb_conta)


def decodificar(conteudo: bytes) -> tuple[str, str]:
    """Devolve (texto, codificação). O BB usa Windows-1252; o Mercado Pago, UTF-8."""
    if conteudo.startswith(b"%PDF"):
        raise ErroDeLeitura("PDF ainda não é aceito; exporte em CSV")
    for codificacao, nome in (("utf-8-sig", "UTF-8"), ("cp1252", "Windows-1252")):
        try:
            return conteudo.decode(codificacao), nome
        except UnicodeDecodeError:
            continue
    raise ErroDeLeitura("formato não reconhecido: o arquivo não parece ser texto")


def ler_arquivo(caminho: Path) -> Extrato:
    texto, _ = decodificar(caminho.read_bytes())
    for importador in IMPORTADORES:
        if importador.reconhece(texto):
            extrato = importador.ler(texto)
            break
    else:
        raise ErroDeLeitura("formato não reconhecido")
    if not extrato.lancamentos:
        raise ErroDeLeitura("nenhum lançamento encontrado")
    if extrato.total_declarado is not None and not extrato.conferido:
        raise ErroDeLeitura(
            f"a soma não confere: os saldos indicam {formatar_centavos(extrato.total_declarado)}, "
            f"mas os lançamentos somam {formatar_centavos(extrato.total_lido)}"
        )
    return extrato
