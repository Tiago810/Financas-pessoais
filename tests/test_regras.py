"""Regras de negócio, sem tela e sem banco."""

from datetime import date

from financas.regras import Resumo, Transacao, resumir


def transacao(tipo, centavos):
    return Transacao(
        conta="manual", data=date(2026, 6, 5), mes_referencia="2026-06",
        descricao="Teste", valor_centavos=centavos, tipo=tipo,
    )


def test_resumo_separa_receitas_e_despesas():
    assert resumir([transacao("receita", 250000), transacao("despesa", -100000)]) == Resumo(250000, 100000)


def test_saldo_do_resumo():
    assert Resumo(receitas=250000, despesas=100000).saldo == 150000


def test_transferencia_nao_e_receita_nem_despesa():
    """Pagar a fatura ou mover dinheiro entre contas próprias não muda o balanço."""
    assert resumir([transacao("transferencia", -80000), transacao("transferencia", 50000)]) == Resumo(0, 0)


def test_estorno_reduz_a_despesa_e_nao_vira_receita():
    assert resumir([transacao("despesa", -10000), transacao("despesa", 3000)]) == Resumo(0, 7000)


def test_mes_vazio():
    assert resumir([]) == Resumo(0, 0)
