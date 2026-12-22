"""Regras de negócio. Não conhece a tela nem o banco de dados."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from financas.conversao import simplificar


@dataclass(frozen=True)
class Transacao:
    conta: str
    data: date
    mes_referencia: str  # AAAA-MM; no cartão, o mês de vencimento da fatura
    descricao: str
    valor_centavos: int  # positivo entra, negativo sai
    tipo: str  # receita, despesa ou transferencia
    categoria: str | None = None
    categoria_origem: str | None = None  # regra, manual ou modelo
    parcela: int | None = None
    total_parcelas: int | None = None
    importacao_id: int | None = None
    chave: str | None = None  # identifica lançamentos importados; vazia nos manuais
    id: int | None = None


@dataclass(frozen=True)
class Importacao:
    arquivo: str
    hash: str
    conta: str
    data_inicial: date
    data_final: date
    total_declarado_centavos: int | None
    total_lido_centavos: int


@dataclass(frozen=True)
class Resumo:
    receitas: int
    despesas: int

    @property
    def saldo(self) -> int:
        return self.receitas - self.despesas


def resumir(transacoes: Iterable[Transacao]) -> Resumo:
    """Transferências ficam de fora; um estorno (despesa positiva) reduz a despesa."""
    receitas = despesas = 0
    for t in transacoes:
        if t.tipo == "receita":
            receitas += t.valor_centavos
        elif t.tipo == "despesa":
            despesas -= t.valor_centavos
    return Resumo(receitas, despesas)


# As compras do cartão já vêm na fatura: contar também o pagamento duplicaria o gasto.
PAGAMENTO_DE_FATURA = re.compile(r"\b(pagamento|pagto|pgto)( d[aeo])? (fatura|cartao( de)? credito)\b")
# Aplicação automática do Banco do Brasil: o dinheiro continua sendo seu.
APLICACAO_AUTOMATICA = re.compile(r"\brende facil\b")


def e_cartao(conta: str) -> bool:
    return conta.endswith("_cartao")


def definir_tipo(conta: str, descricao: str, valor_centavos: int) -> str:
    if e_cartao(conta):
        return "despesa"  # inclusive estornos, que reduzem o gasto em vez de virar receita
    texto = simplificar(descricao)
    if APLICACAO_AUTOMATICA.search(texto) or (valor_centavos < 0 and PAGAMENTO_DE_FATURA.search(texto)):
        return "transferencia"
    return "receita" if valor_centavos > 0 else "despesa"


def _pode_formar_par(t: Transacao) -> bool:
    if t.conta == "manual":
        return False
    if e_cartao(t.conta):
        # Pix no crédito e pagamento de fatura movem dinheiro; compras não.
        return t.tipo == "transferencia" or simplificar(t.descricao).startswith("pix")
    return t.tipo != "transferencia"


def encontrar_pares(novas: Iterable[Transacao], todas: Iterable[Transacao]) -> list[tuple[Transacao, Transacao]]:
    """Mesmo valor saindo de uma conta e entrando em outra, com até um dia de diferença.

    É só um palpite: duas pessoas podem ter movimentado o mesmo valor. Quem decide é o usuário.
    """
    livres = {t.id: t for t in todas if _pode_formar_par(t)}
    pares = []
    for nova in novas:
        if nova.id not in livres:
            continue
        candidatas = [
            t for t in livres.values()
            if t.conta != nova.conta
            and t.valor_centavos == -nova.valor_centavos
            and abs((t.data - nova.data).days) <= 1
            and not (t.tipo == nova.tipo == "transferencia")  # as duas já estão resolvidas
        ]
        if candidatas:
            # Prefere a conta corrente: no Pix no crédito, o dinheiro passa por ela.
            par = min(candidatas, key=lambda t: (e_cartao(t.conta), abs((t.data - nova.data).days)))
            pares.append((nova, par))
            del livres[nova.id], livres[par.id]
    return pares
