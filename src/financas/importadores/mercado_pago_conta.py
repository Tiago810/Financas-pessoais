"""Extrato da conta do Mercado Pago em CSV.

O nome do arquivo é igual nos dois layouts, então o cabeçalho decide.
"""

from datetime import date, datetime, timedelta, timezone

from financas.conversao import converter_centavos_com_sinal, converter_decimal_com_ponto
from financas.importadores.base import Extrato, Lancamento, Linha, converter_linhas, ler_tabela, tem_cabecalho

CONTA = "mp_conta"
SEPARADOR = ";"
SALDOS = {"INITIAL_BALANCE", "FINAL_BALANCE"}
ANTIGO = {"RELEASE_DATE", "TRANSACTION_TYPE", "REFERENCE_ID", "TRANSACTION_NET_AMOUNT"}
NOVO = {"SETTLEMENT_DATE", "TRANSACTION_TYPE", "REAL_AMOUNT"}

# Deslocamento fixo: o Brasil não tem horário de verão desde 2019, e o Windows
# não traz a base de fusos que o ZoneInfo exige.
BRASILIA = timezone(timedelta(hours=-3))


def reconhece(texto: str) -> bool:
    return tem_cabecalho(texto, SEPARADOR, ANTIGO) or tem_cabecalho(texto, SEPARADOR, NOVO)


def ler(texto: str) -> Extrato:
    if tem_cabecalho(texto, SEPARADOR, ANTIGO):
        return _ler_antigo(texto)
    return Extrato(CONTA, converter_linhas(ler_tabela(texto, SEPARADOR, NOVO), _linha_nova))


def _ler_antigo(texto: str) -> Extrato:
    declarado = None
    if tem_cabecalho(texto, SEPARADOR, SALDOS):
        # Só a primeira linha após o cabeçalho traz os saldos; o resto é a outra tabela.
        primeira = [next(ler_tabela(texto, SEPARADOR, SALDOS))]
        declarado = converter_linhas(iter(primeira), _variacao_do_saldo)[0]
    return Extrato(CONTA, converter_linhas(ler_tabela(texto, SEPARADOR, ANTIGO), _linha_antiga), declarado)


def _variacao_do_saldo(linha: Linha) -> int:
    return converter_centavos_com_sinal(linha["FINAL_BALANCE"]) - converter_centavos_com_sinal(linha["INITIAL_BALANCE"])


def _linha_antiga(linha: Linha) -> Lancamento | None:
    valor = converter_centavos_com_sinal(linha["TRANSACTION_NET_AMOUNT"])
    data = datetime.strptime(linha["RELEASE_DATE"], "%d-%m-%Y").date()
    return Lancamento(data, linha["TRANSACTION_TYPE"], valor, linha["REFERENCE_ID"]) if valor else None


def _linha_nova(linha: Linha) -> Lancamento | None:
    valor = converter_decimal_com_ponto(linha["REAL_AMOUNT"])
    descricao = linha.get("DESCRIPTION") or linha.get("PAYMENT_METHOD_TYPE") or linha["TRANSACTION_TYPE"]
    data = _data_em_brasilia(linha["SETTLEMENT_DATE"])
    return Lancamento(data, descricao, valor, linha.get("SOURCE_ID", "")) if valor else None


def _data_em_brasilia(texto: str) -> date:
    momento = datetime.fromisoformat(texto)
    if momento.tzinfo is None:
        return momento.date()
    return momento.astimezone(BRASILIA).date()
