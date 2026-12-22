"""Dados fictícios para experimentar a análise sem usar os próprios.

Servem para testar o código. Não servem para tirar conclusões nem para avaliar um
modelo: os padrões que aparecem são os que foram escritos aqui.
"""

import random
import sqlite3
from datetime import date

from financas import banco
from financas.regras import Transacao

MESES = 14
PRIMEIRO_MES = (2025, 10)
# (descrição, categoria, vezes por mês, valor mínimo e máximo em centavos)
HABITOS = (
    ("SUPERMERCADO BOA COMPRA", "mercado", 4, 9_000, 26_000),
    ("PADARIA DA PRACA", "restaurantes", 6, 900, 3_200),
    ("RESTAURANTE DO CAMPUS", "restaurantes", 5, 1_800, 4_500),
    ("UBER *TRIP", "transporte", 5, 900, 3_800),
    ("POSTO CENTRAL", "transporte", 1, 8_000, 16_000),
    ("FARMACIA POPULAR", "saúde", 1, 1_500, 9_000),
    ("CINEMA SHOPPING", "lazer", 1, 2_400, 7_000),
)
FIXAS = (
    ("Aluguel", "moradia", 10, 95_000),
    ("Condomínio", "moradia", 10, 21_000),
    ("Internet", "moradia", 15, 9_990),
)
# (descrição, categoria, mês da compra a partir do início, parcelas, valor da parcela)
PARCELADAS = (
    ("LOJA DE ELETRONICOS", "compras", 1, 10, 18_990),
    ("CURSO ONLINE", "educação", 5, 6, 8_900),
    ("LOJA DE MOVEIS", "compras", 9, 12, 14_500),
    ("PASSAGEM AEREA", "lazer", 12, 5, 22_000),
)


def _mes(passo: int) -> tuple[int, int]:
    ano, mes = PRIMEIRO_MES
    return ano + (mes - 1 + passo) // 12, (mes - 1 + passo) % 12 + 1


def gerar(conexao: sqlite3.Connection, semente: int = 42) -> None:
    sorteio = random.Random(semente)  # a semente fixa gera sempre os mesmos dados

    def gravar(conta, dia, passo, descricao, centavos, tipo, categoria=None, **outros):
        ano, mes = _mes(passo)
        banco.inserir(conexao, Transacao(
            conta, dia, f"{ano}-{mes:02}", descricao, centavos, tipo, categoria=categoria,
            categoria_origem="manual" if categoria else None, **outros,
        ))

    for passo in range(MESES):
        ano, mes = _mes(passo)
        gravar("bb_conta", date(ano, mes, 5), passo, "Recebimento de Proventos", 285_000, "receita", "salário")
        for descricao, categoria, dia, valor in FIXAS:
            gravar("bb_conta", date(ano, mes, dia), passo, descricao, -valor, "despesa", categoria)
        gravar("bb_conta", date(ano, mes, 12), passo, "Pagto cartão crédito", -90_000, "transferencia")

        dezembro = 1.6 if mes == 12 else 1.0
        for descricao, categoria, vezes, minimo, maximo in HABITOS:
            for _ in range(round(vezes * dezembro)):
                valor = sorteio.randint(minimo, maximo)
                gravar("mp_cartao", date(ano, mes, sorteio.randint(1, 28)), passo, descricao, -valor, "despesa", categoria)
        if passo % 5 == 3:
            gravar("mp_cartao", date(ano, mes, 20), passo, "LOJA SEM NOME", -sorteio.randint(5_000, 30_000), "despesa")

        for descricao, categoria, inicio, total, valor in PARCELADAS:
            parcela = passo - inicio + 1
            if 1 <= parcela <= total:
                compra = date(*_mes(inicio), 18)
                gravar(
                    "mp_cartao", compra, passo, descricao, -valor, "despesa", categoria,
                    parcela=parcela, total_parcelas=total,
                )
