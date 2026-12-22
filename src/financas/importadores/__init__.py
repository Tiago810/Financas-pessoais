"""Leitura dos arquivos dos bancos. Para um formato novo, crie um módulo e inclua-o na lista."""

from pathlib import Path

from financas.conversao import formatar_centavos
from financas.importadores import bb_cartao, bb_conta, mercado_pago_cartao, mercado_pago_conta
from financas.importadores.arquivo import PedirSenha, ler_texto
from financas.importadores.base import ErroDeLeitura, Extrato, Lancamento

__all__ = ["ErroDeLeitura", "Extrato", "Lancamento", "PedirSenha", "ler_arquivo", "ler_texto"]

IMPORTADORES = (mercado_pago_conta, bb_conta, mercado_pago_cartao, bb_cartao)


def ler_arquivo(caminho: Path, pedir_senha: PedirSenha | None = None) -> Extrato:
    texto, _ = ler_texto(caminho, pedir_senha)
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
            f"a soma não confere: o arquivo declara {formatar_centavos(extrato.total_declarado)}, "
            f"mas os lançamentos lidos somam {formatar_centavos(extrato.total_lido)}"
        )
    return extrato
