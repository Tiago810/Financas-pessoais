"""Gráficos da análise. Recebem tabelas em centavos, prontas de `analise.py`."""

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter

# Azul e laranja continuam distintos para quem tem daltonismo.
AZUL, LARANJA = "#257de0", "#f47230"
TEXTO, TEXTO_LEVE, GRADE = "#191919", "#666666", "#e6e6e6"
CLARO_PARA_ESCURO = LinearSegmentedColormap.from_list("azul", ["#ffffff", "#cce3fd", "#6aabf1", "#257de0", "#0e3d7e"])


def reais(centavos: float) -> str:
    return f"R$ {centavos / 100:,.0f}".replace(",", ".")


def _eixos(titulo: str, altura: float = 4, largura: float = 9) -> Axes:
    _, ax = plt.subplots(figsize=(largura, altura), layout="constrained")
    ax.set_title(titulo, loc="left", color=TEXTO, fontweight="bold", pad=12)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRADE)
    ax.tick_params(colors=TEXTO_LEVE, length=0)
    ax.set_axisbelow(True)
    return ax


def _barras_horizontais(titulo: str, valores: pd.Series) -> Axes:
    ax = _eixos(titulo, altura=0.38 * len(valores) + 1)
    valores = valores[::-1]  # o Matplotlib desenha de baixo para cima
    barras = ax.barh(valores.index, valores, height=0.6, color=AZUL)
    ax.bar_label(barras, labels=[reais(v) for v in valores], padding=4, color=TEXTO)
    ax.margins(x=0.12)
    ax.xaxis.set_visible(False)  # cada barra já traz o valor
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", colors=TEXTO)
    return ax


def _colunas(titulo: str, valores: pd.Series) -> Axes:
    ax = _eixos(titulo)
    barras = ax.bar([str(x) for x in valores.index], valores, width=0.5, color=AZUL)
    ax.bar_label(barras, labels=[reais(v) for v in valores], padding=3, color=TEXTO)
    ax.margins(y=0.12)
    ax.yaxis.set_visible(False)
    return ax


def evolucao(tabela: pd.DataFrame) -> Axes:
    ax = _eixos("Receitas e despesas por mês")
    posicoes = range(len(tabela))
    ax.bar([p - 0.2 for p in posicoes], tabela["receitas"], width=0.36, color=AZUL, label="Receitas")
    ax.bar([p + 0.2 for p in posicoes], tabela["despesas"], width=0.36, color=LARANJA, label="Despesas")
    ax.set_xticks(list(posicoes), [f"{mes:%m/%y}" for mes in tabela.index])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: reais(v)))
    ax.grid(axis="y", color=GRADE, linewidth=0.8)
    ax.legend(frameon=False, ncols=2, loc="lower right", bbox_to_anchor=(1, 1), labelcolor=TEXTO)
    return ax


def categorias(tabela: pd.DataFrame) -> Axes:
    return _barras_horizontais("Gasto por categoria no período", tabela.sum())


def categorias_por_mes(tabela: pd.DataFrame) -> Axes:
    ax = _eixos("Gasto por categoria e mês (mais escuro, maior)", altura=0.4 * len(tabela.columns) + 1.2, largura=11)
    valores = tabela.T
    limite = max(valores.to_numpy().max(), 1)
    ax.pcolormesh(valores, cmap=CLARO_PARA_ESCURO, vmin=0, vmax=limite, edgecolors="white", linewidth=2)
    for linha, categoria in enumerate(valores.index):
        for coluna, valor in enumerate(valores.loc[categoria]):
            if valor:
                cor = "white" if valor > 0.55 * limite else TEXTO
                numero = f"{valor / 100:,.0f}".replace(",", ".")
                ax.text(coluna + 0.5, linha + 0.5, numero, ha="center", va="center", color=cor, fontsize=8)
    ax.set_xticks([x + 0.5 for x in range(len(tabela))], [f"{mes:%m/%y}" for mes in tabela.index])
    ax.set_yticks([y + 0.5 for y in range(len(valores))], valores.index)
    ax.tick_params(axis="y", colors=TEXTO)
    ax.invert_yaxis()
    ax.spines["bottom"].set_visible(False)
    return ax


def estabelecimentos(tabela: pd.DataFrame) -> Axes:
    return _barras_horizontais("Onde o dinheiro mais foi gasto", tabela["total"])


def dias_da_semana(serie: pd.Series) -> Axes:
    return _colunas("Gasto médio por dia da semana", serie)


def parcelas(serie: pd.Series) -> Axes:
    serie = serie.set_axis([f"{mes:%m/%y}" for mes in serie.index])
    return _colunas("Parcelas já comprometidas nos próximos meses", serie)
