"""Extrato da conta corrente do Banco do Brasil em CSV."""

from datetime import datetime

from financas.conversao import converter_centavos_com_sinal, simplificar
from financas.importadores.base import Extrato, Lancamento, Linha, converter_linhas, ler_tabela, tem_cabecalho

CONTA = "bb_conta"
SEPARADOR = ","
COLUNA_DOCUMENTO = "N° documento"  # sinal de grau (°), e não o ordinal (º)
COLUNAS = {"Data", "Lançamento", "Detalhes", "Valor", "Tipo Lançamento"}

SALDO_INICIAL = "saldo anterior"
SALDO_FINAL = "s a l d o"
SALDOS = {SALDO_INICIAL, SALDO_FINAL, "saldo do dia"}


def reconhece(texto: str) -> bool:
    return tem_cabecalho(texto, SEPARADOR, COLUNAS)


def ler(texto: str) -> Extrato:
    saldos: dict[str, int] = {}

    def converter(linha: Linha) -> Lancamento | None:
        valor = converter_centavos_com_sinal(linha["Valor"])
        lancamento = simplificar(linha["Lançamento"])
        if lancamento in SALDOS:
            saldos[lancamento] = valor
            return None
        if not valor:
            return None
        tipo = simplificar(linha["Tipo Lançamento"])
        if tipo not in ("entrada", "saida"):
            raise ValueError(f"tipo de lançamento desconhecido: {linha['Tipo Lançamento']!r}")
        # O tipo decide o sinal: não dependemos de o valor vir com "-".
        valor = abs(valor) if tipo == "entrada" else -abs(valor)
        descricao = " - ".join(filter(None, (linha["Lançamento"], linha["Detalhes"])))
        data = datetime.strptime(linha["Data"], "%d/%m/%Y").date()
        # O BB repete o número do documento; ele só ajuda junto com os outros campos.
        return Lancamento(data, descricao, valor, linha.get(COLUNA_DOCUMENTO, ""))

    lancamentos = converter_linhas(ler_tabela(texto, SEPARADOR, COLUNAS), converter)
    declarado = None
    if SALDO_INICIAL in saldos and SALDO_FINAL in saldos:
        declarado = saldos[SALDO_FINAL] - saldos[SALDO_INICIAL]
    return Extrato(CONTA, lancamentos, declarado)
