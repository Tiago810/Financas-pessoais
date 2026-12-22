"""Cálculos da análise exploratória, em Pandas. Dinheiro sempre em centavos.

Aqui só há contas; os gráficos ficam em `graficos.py`. O mês é o de referência:
no cartão, o do vencimento da fatura.
"""

import sqlite3

import pandas as pd

from financas import banco
from financas.categorias import estabelecimento

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def carregar(conexao: sqlite3.Connection) -> pd.DataFrame:
    """Uma linha por transação. `gasto` é positivo em despesas e negativo em estornos."""
    transacoes = banco.listar_todas(conexao)
    if not transacoes:
        raise ValueError("não há lançamentos; use primeiro: uv run financas importar ARQUIVO")
    df = pd.DataFrame(
        {
            "conta": t.conta,
            "data": pd.Timestamp(t.data),
            "mes": pd.Period(t.mes_referencia, "M"),
            "descricao": t.descricao,
            "estabelecimento": estabelecimento(t.descricao),
            "tipo": t.tipo,
            "categoria": t.categoria or "sem categoria",
            "categoria_origem": t.categoria_origem,
            "valor": t.valor_centavos,
            "parcela": t.parcela,
            "total_parcelas": t.total_parcelas,
        }
        for t in transacoes
    )
    df["gasto"] = (-df["valor"]).where(df["tipo"] == "despesa", 0)
    return df.astype({"parcela": "Int64", "total_parcelas": "Int64"})


def _todos_os_meses(df: pd.DataFrame) -> pd.PeriodIndex:
    """Sem buracos: um mês sem lançamentos também é informação."""
    return pd.period_range(df["mes"].min(), df["mes"].max(), freq="M", name="mes")


def cobertura(df: pd.DataFrame) -> pd.DataFrame:
    """Lançamentos por conta e mês. Um zero no meio costuma ser um arquivo não importado."""
    tabela = pd.crosstab(df["conta"], df["mes"])
    return tabela.reindex(columns=_todos_os_meses(df), fill_value=0)


def evolucao_mensal(df: pd.DataFrame) -> pd.DataFrame:
    receitas = df[df["tipo"] == "receita"].groupby("mes")["valor"].sum()
    despesas = df.groupby("mes")["gasto"].sum()
    tabela = pd.DataFrame({"receitas": receitas, "despesas": despesas}).reindex(_todos_os_meses(df)).fillna(0).astype(int)
    tabela["saldo"] = tabela["receitas"] - tabela["despesas"]
    return tabela


def gasto_por_categoria(df: pd.DataFrame) -> pd.DataFrame:
    """Meses nas linhas e categorias nas colunas, da maior para a menor no total."""
    despesas = df[df["tipo"] == "despesa"]
    tabela = despesas.pivot_table(index="mes", columns="categoria", values="gasto", aggfunc="sum", fill_value=0)
    tabela = tabela.reindex(_todos_os_meses(df), fill_value=0)
    return tabela[tabela.sum().sort_values(ascending=False).index]


def maiores_estabelecimentos(df: pd.DataFrame, quantidade: int = 10) -> pd.DataFrame:
    despesas = df[df["tipo"] == "despesa"]
    tabela = despesas.groupby("estabelecimento").agg(
        total=("gasto", "sum"), compras=("gasto", lambda gastos: int((gastos > 0).sum()))
    )
    return tabela.sort_values("total", ascending=False).head(quantidade)


def gasto_por_dia_da_semana(df: pd.DataFrame) -> pd.Series:
    """Média por dia: total das segundas dividido por quantas segundas houve no período.

    Ficam de fora encargos, que não são uma decisão de compra, e compras parceladas,
    que repetem a data original em toda fatura.
    """
    compras = df[(df["tipo"] == "despesa") & df["parcela"].isna() & (df["categoria"] != "encargos")]
    if compras.empty:
        return pd.Series(0, index=DIAS, dtype=float)
    calendario = pd.date_range(compras["data"].min(), compras["data"].max())
    ocorrencias = calendario.day_of_week.value_counts().reindex(range(7), fill_value=0)
    totais = compras.groupby(compras["data"].dt.day_of_week)["gasto"].sum().reindex(range(7), fill_value=0)
    media = (totais / ocorrencias).fillna(0)
    media.index = pd.Index(DIAS)
    return media


def parcelas_futuras(df: pd.DataFrame) -> pd.Series:
    """Quanto já está comprometido em cada mês depois da última fatura de cada cartão."""
    parceladas = df[df["parcela"].notna() & (df["gasto"] > 0)]
    futuras: dict[pd.Period, int] = {}
    ultima_fatura = df.groupby("conta")["mes"].max()
    compra = ["conta", "data", "descricao", "gasto", "total_parcelas"]
    for (conta, _, _, gasto, total), grupo in parceladas.groupby(compra):
        ultima = grupo["parcela"].max()
        # Mais de uma linha com a mesma parcela: são compras iguais no mesmo dia.
        linhas = grupo[grupo["parcela"] == ultima]
        for passo in range(1, int(total - ultima) + 1):
            mes = linhas["mes"].iloc[0] + passo
            if mes > ultima_fatura[conta]:
                futuras[mes] = futuras.get(mes, 0) + int(gasto) * len(linhas)
    return pd.Series(futuras, dtype="int64").sort_index()
