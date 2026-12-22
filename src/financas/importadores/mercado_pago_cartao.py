"""Fatura do cartão do Mercado Pago em PDF."""

import re
from datetime import datetime

from financas.conversao import converter_centavos_com_sinal, mes_da_data, simplificar
from financas.importadores.base import ErroDeLeitura, Extrato, Lancamento, deduzir_data

CONTA = "mp_cartao"
INICIO = "Movimentações na fatura"
VALOR = r"(?P<valor>(?:- ?)?R\$ ?-? ?[\d.]+,\d{2})"
# 09/10 CELULAR EXEMPLO Parcela 14 de 18 R$ 30,00
LANCAMENTO = re.compile(
    rf"(?P<dia>\d{{2}})/(?P<mes>\d{{2}}) (?P<descricao>.+?)"
    rf"(?: Parcela (?P<parcela>\d{{1,2}}) de (?P<total>\d{{1,2}}))? {VALOR}"
)
TOTAL = re.compile(rf"Total {VALOR}")
FECHAMENTO = re.compile(r"Fechamento da fatura.{0,80}?(\d{2}/\d{2}/\d{4})", re.DOTALL)
VENCIMENTO = re.compile(r"(?:Vence em|Vencimento).{0,80}?(\d{2}/\d{2}/\d{4})", re.DOTALL)


def reconhece(texto: str) -> bool:
    return "Mercado Pago" in texto and (INICIO in texto or "Linha Digitável" in texto)


def ler(texto: str) -> Extrato:
    if INICIO not in texto:
        raise ErroDeLeitura("este PDF traz só o boleto, sem as compras; baixe a fatura detalhada no app")
    fechamento, vencimento = FECHAMENTO.search(texto), VENCIMENTO.search(texto)
    if not (fechamento and vencimento):
        raise ErroDeLeitura("não encontrei o fechamento ou o vencimento da fatura")
    data_fechamento = datetime.strptime(fechamento[1], "%d/%m/%Y").date()
    data_vencimento = datetime.strptime(vencimento[1], "%d/%m/%Y").date()

    lancamentos = []
    # Depois do total vêm os lançamentos futuros, que são de outra fatura.
    for linha in texto.split(INICIO, 1)[1].splitlines():
        if total := TOTAL.fullmatch(linha.strip()):
            declarado = -converter_centavos_com_sinal(total["valor"])
            return Extrato(CONTA, lancamentos, declarado, mes_da_data(data_vencimento))
        achado = LANCAMENTO.fullmatch(linha.strip())
        if not achado or simplificar(achado["descricao"]).startswith("pagamento da fatura"):
            continue
        valor = converter_centavos_com_sinal(achado["valor"])
        credito = valor < 0 or simplificar(achado["descricao"]).startswith("estorno")
        numero = int(achado["parcela"]) if achado["parcela"] else None
        lancamentos.append(Lancamento(
            data=deduzir_data(int(achado["dia"]), int(achado["mes"]), data_fechamento, numero or 1),
            descricao=achado["descricao"],
            valor_centavos=abs(valor) if credito else -valor,
            parcela=numero,
            total_parcelas=int(achado["total"]) if numero else None,
        ))
    raise ErroDeLeitura("não encontrei o total da fatura")
