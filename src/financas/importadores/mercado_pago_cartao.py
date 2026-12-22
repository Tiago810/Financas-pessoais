"""Fatura do cartão do Mercado Pago em PDF.

O texto não informa se um lançamento avulso soma ou desconta. Por isso, o resumo da
primeira página serve de gabarito: consumos, encargos e créditos precisam bater com
os lançamentos. Se algum não bater, a fatura é recusada.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime

from financas.conversao import converter_centavos_com_sinal, mes_da_data, simplificar
from financas.importadores.base import ErroDeLeitura, Extrato, Lancamento, deduzir_data

CONTA = "mp_cartao"
INICIO = "Movimentações na fatura"
FIM = "Lançamentos futuros"
VALOR = r"(?P<valor>(?:- ?)?R\$ ?-? ?[\d.]+,\d{2})"
# 09/10 CELULAR EXEMPLO Parcela 14 de 18 R$ 30,00
LANCAMENTO = re.compile(
    rf"(?P<dia>\d{{2}})/(?P<mes>\d{{2}}) (?P<descricao>.+?)"
    rf"(?: Parcela (?P<parcela>\d{{1,2}}) de (?P<total>\d{{1,2}}))? {VALOR}"
)
CARTAO = re.compile(r"Cartão .*\[\*+\d+\]")
TOTAL = re.compile(rf"Total {VALOR}")
ITEM_DO_RESUMO = re.compile(rf"\s*(?P<titulo>.+?) {VALOR}")
FECHAMENTO = re.compile(r"Fechamento da fatura.{0,80}?(\d{2}/\d{2}/\d{4})", re.DOTALL)
VENCIMENTO = re.compile(r"(?:Vence em|Vencimento).{0,80}?(\d{2}/\d{2}/\d{4})", re.DOTALL)
ENCARGO = re.compile(r"\b(iof|juros|multa|tarifa|encargos?)\b")


@dataclass(frozen=True)
class Resumo:
    consumos: int
    encargos: int
    creditos: int  # pagamentos e créditos devolvidos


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

    capa, detalhes = texto.split(INICIO, 1)
    resumo = _ler_resumo(capa)
    avulsos, compras = _ler_secoes(detalhes, data_fechamento)
    if -sum(x.valor_centavos for x in compras) != resumo.consumos:
        raise ErroDeLeitura("as compras não conferem com os consumos do resumo da fatura")
    lancamentos = _definir_sinais(avulsos, resumo) + compras
    # Tudo já foi conferido com o resumo: o total declarado é o que ele descreve.
    declarado = sum(x.valor_centavos for x in lancamentos if not x.pagamento)
    return Extrato(CONTA, lancamentos, declarado, mes_da_data(data_vencimento))


def _ler_resumo(capa: str) -> Resumo:
    """Lê os itens entre 'Consumos de' e 'Total'. Há duas colunas na mesma linha."""
    itens: dict[str, int] = {}
    dentro = False
    for linha in capa.splitlines():
        dentro = dentro or linha.startswith("Consumos de")
        if dentro and TOTAL.fullmatch(linha.strip()):
            break
        if dentro:
            for item in ITEM_DO_RESUMO.finditer(linha):
                itens[simplificar(item["titulo"])] = converter_centavos_com_sinal(item["valor"])
    else:
        raise ErroDeLeitura("não encontrei o resumo com os totais da fatura")

    consumos = creditos = encargos = 0
    for titulo, valor in itens.items():
        if titulo.startswith("consumos"):
            consumos += valor
        elif titulo.startswith("pagamentos e creditos"):
            creditos += abs(valor)
        elif not titulo.startswith("total da fatura"):  # total da fatura anterior
            encargos += valor
    return Resumo(consumos, encargos, creditos)


def _ler_secoes(detalhes: str, fechamento: date) -> tuple[list[Lancamento], list[Lancamento]]:
    """Separa os lançamentos avulsos, que vêm antes do primeiro cartão, das compras."""
    avulsos: list[Lancamento] = []
    compras: list[Lancamento] = []
    secao: list[Lancamento] = []
    for linha in map(str.strip, detalhes.splitlines()):
        if linha.startswith(FIM):
            break
        if CARTAO.match(linha):
            avulsos += secao
            secao = []
        elif total := TOTAL.fullmatch(linha):
            if not secao:
                continue
            if -sum(x.valor_centavos for x in secao) != converter_centavos_com_sinal(total["valor"]):
                raise ErroDeLeitura("uma das seções de compras não confere com o total dela")
            compras += secao
            secao = []
        elif achado := LANCAMENTO.fullmatch(linha):
            lancamento = _lancamento(achado, fechamento)
            if lancamento.valor_centavos:
                secao.append(lancamento)
    if not compras:
        return avulsos + secao, []  # mês só com encargos ou pagamento
    if secao:
        raise ErroDeLeitura("uma das seções de compras terminou sem o total")
    return avulsos, compras


def _lancamento(achado: re.Match, fechamento: date) -> Lancamento:
    titulo = simplificar(achado["descricao"])
    valor = converter_centavos_com_sinal(achado["valor"])
    pagamento = titulo.startswith("pagamento da fatura")
    credito = pagamento or valor < 0 or titulo.startswith("estorno")
    parcela = int(achado["parcela"]) if achado["parcela"] else None
    return Lancamento(
        data=deduzir_data(int(achado["dia"]), int(achado["mes"]), fechamento, parcela or 1),
        descricao=achado["descricao"],
        valor_centavos=abs(valor) if credito else -valor,
        parcela=parcela,
        total_parcelas=int(achado["total"]) if parcela else None,
        pagamento=pagamento,
    )


def _definir_sinais(avulsos: list[Lancamento], resumo: Resumo) -> list[Lancamento]:
    """Testa os avulsos sem sinal claro como cobrança e como crédito; o resumo decide."""
    como_cobranca = avulsos
    como_credito = [
        x if x.valor_centavos > 0 or ENCARGO.search(simplificar(x.descricao)) else x.com_sinal_trocado()
        for x in avulsos
    ]
    for hipotese in (como_cobranca, como_credito):
        encargos = -sum(x.valor_centavos for x in hipotese if x.valor_centavos < 0)
        creditos = sum(x.valor_centavos for x in hipotese if x.valor_centavos > 0)
        if (encargos, creditos) == (resumo.encargos, resumo.creditos):
            return hipotese
    raise ErroDeLeitura("os encargos e créditos não conferem com o resumo da fatura")
