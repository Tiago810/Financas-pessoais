# %% [markdown]
# # Análise exploratória
#
# Abra no VS Code e clique em **Run Cell** acima de cada bloco. É um arquivo `.py`, e
# não `.ipynb`, de propósito: os resultados nunca são gravados no arquivo, então seus
# dados não vão parar no Git.

# %%
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt

from financas import analise, banco, demonstracao, graficos

# True: dados fictícios. False: os seus, em FinancasPessoais/.
DEMONSTRACAO = True

if DEMONSTRACAO:
    with tempfile.TemporaryDirectory() as pasta:
        conexao = banco.abrir(Path(pasta) / "financas.db")
        demonstracao.gerar(conexao)
        df = analise.carregar(conexao)
        conexao.close()
else:
    conexao = banco.abrir(banco.caminho_padrao())
    df = analise.carregar(conexao)
    conexao.close()

print(f"{len(df)} lançamentos, de {df['data'].min():%d/%m/%Y} a {df['data'].max():%d/%m/%Y}")

# %% [markdown]
# ## 1. Os dados estão completos?
#
# Comece sempre por aqui. Um zero no meio costuma ser um arquivo que faltou importar,
# e um mês incompleto parece um mês econômico.

# %%
analise.cobertura(df)

# %%
despesas = df[df["tipo"] == "despesa"]
sem_categoria = despesas.loc[despesas["categoria"] == "sem categoria", "gasto"].sum() / despesas["gasto"].sum()
print(f"{sem_categoria:.0%} do valor gasto está sem categoria")

# %% [markdown]
# ## 2. Sobra ou falta dinheiro no mês?
#
# No cartão, a compra conta no mês em que a fatura vence.

# %%
mensal = analise.evolucao_mensal(df)
graficos.evolucao(mensal)
plt.show()

# %% [markdown]
# A mediana é menos afetada por um mês fora do comum do que a média. Se as duas forem
# muito diferentes, procure o mês que puxou a média.

# %%
(mensal / 100).agg(["mean", "median", "min", "max"]).round(2)

# %% [markdown]
# ## 3. Para onde vai o dinheiro?

# %%
por_categoria = analise.gasto_por_categoria(df)
graficos.categorias(por_categoria)
plt.show()

# %%
graficos.categorias_por_mes(por_categoria)
plt.show()

# %% [markdown]
# ## 4. Quais lugares pesam mais?
#
# Compare o total com o número de compras: poucos gastos grandes e muitos gastos
# pequenos pedem decisões diferentes.

# %%
lugares = analise.maiores_estabelecimentos(df)
graficos.estabelecimentos(lugares)
plt.show()

# %%
lugares.assign(por_compra=(lugares["total"] / lugares["compras"] / 100).round(2), total=lugares["total"] / 100)

# %% [markdown]
# ## 5. Em que dia da semana gasto mais?
#
# Cuidado: com poucos meses, uma única compra grande muda o resultado. No extrato da
# conta, a data também pode ser a do processamento, e não a da compra.

# %%
graficos.dias_da_semana(analise.gasto_por_dia_da_semana(df))
plt.show()

# %% [markdown]
# ## 6. Quanto dos próximos meses já está comprometido?

# %%
futuras = analise.parcelas_futuras(df)
if futuras.empty:
    print("Nenhuma parcela a vencer.")
else:
    graficos.parcelas(futuras)
    plt.show()

# %% [markdown]
# ## 7. Suas perguntas
#
# Escreva a pergunta antes do código. Exemplo: "gasto mais com transporte nos meses de aula?"

# %%
