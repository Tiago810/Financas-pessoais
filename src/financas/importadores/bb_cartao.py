"""Fatura do cartão do Banco do Brasil (Ourocard) em PDF."""

import re
from datetime import datetime

from financas.conversao import converter_centavos_com_sinal, mes_da_data
from financas.importadores.base import ErroDeLeitura, Extrato, Lancamento, deduzir_data

CONTA = "bb_cartao"
VALOR = r"R\$ ?(?P<valor>-? ?[\d.]+,\d{2})"
# 16/10 LANCHE EXEMPLO FLORIANOPOLIS BR R$ 19,00
LANCAMENTO = re.compile(rf"(?P<dia>\d{{2}})/(?P<mes>\d{{2}}) (?P<descricao>.+?)(?: [A-Z]{{2}})? {VALOR}")
PARCELA = re.compile(r" ?(?P<anuidade>TIT-?)?PARC ?(?P<parcela>\d{2})/(?P<total>\d{2})")
PAGAMENTO = re.compile(r"(pgto|pagto|pagamento)\b", re.IGNORECASE)
SALDO_ANTERIOR = re.compile(rf"^SALDO FATURA ANTERIOR.*? {VALOR}$", re.MULTILINE)
TOTAL = re.compile(rf"^Total da Fatura {VALOR}$", re.MULTILINE)
FECHAMENTO = re.compile(r"Fatura fechada em (\d{2}/\d{2}/\d{4})")
VENCIMENTO = re.compile(r"Vencimento.{0,80}?(\d{2}/\d{2}/\d{4})", re.DOTALL)


def reconhece(texto: str) -> bool:
    return "Lançamentos nesta fatura" in texto and ("Ourocard" in texto or "Banco do Brasil" in texto)


def ler(texto: str) -> Extrato:
    fechamento, vencimento, total = FECHAMENTO.search(texto), VENCIMENTO.search(texto), TOTAL.search(texto)
    if not (fechamento and vencimento and total):
        raise ErroDeLeitura("não encontrei o fechamento, o vencimento ou o total da fatura")
    data_fechamento = datetime.strptime(fechamento[1], "%d/%m/%Y").date()
    data_vencimento = datetime.strptime(vencimento[1], "%d/%m/%Y").date()

    lancamentos = []
    for linha in texto.splitlines():
        achado = LANCAMENTO.fullmatch(linha.strip())
        if not achado:
            continue
        valor = converter_centavos_com_sinal(achado["valor"])
        if not valor:
            continue
        descricao = achado["descricao"]
        pagamento = valor < 0 and PAGAMENTO.match(descricao) is not None
        parcela = PARCELA.search(descricao)
        numero = int(parcela["parcela"]) if parcela else None
        descricao = PARCELA.sub("", descricao).strip()
        # Na anuidade (TIT-PARC) a data é a da cobrança; nas compras, a da compra original.
        parcela_da_data = 1 if not parcela or parcela["anuidade"] else numero
        lancamentos.append(Lancamento(
            data=deduzir_data(int(achado["dia"]), int(achado["mes"]), data_fechamento, parcela_da_data),
            descricao=descricao,
            valor_centavos=-valor,  # na fatura, compra é positiva
            parcela=numero,
            total_parcelas=int(parcela["total"]) if parcela else None,
            pagamento=pagamento,
        ))

    # O total inclui o que sobrou da fatura anterior, que não é gasto novo.
    pagamentos = sum(x.valor_centavos for x in lancamentos if x.pagamento)
    anterior = SALDO_ANTERIOR.search(texto)
    sobra = converter_centavos_com_sinal(anterior["valor"]) - pagamentos if anterior else 0
    declarado = -(converter_centavos_com_sinal(total["valor"]) - sobra)
    return Extrato(CONTA, lancamentos, declarado, mes_da_data(data_vencimento))
