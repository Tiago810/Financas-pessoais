"""Regras de negócio. Não conhece a tela nem o banco de dados."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date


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
