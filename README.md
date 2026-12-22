# Finanças Pessoais

Controle financeiro pessoal no terminal, em Python e SQLite.

Comecei este projeto para praticar programação sem usar IA. Agora ele também serve para treinar desenvolvimento com o Claude: especificar, revisar e testar cada mudança. O objetivo final é importar extratos bancários e usar os dados em análise exploratória e machine learning.

## O que já funciona

- Registrar, alterar e excluir receitas e despesas por mês
- Exibir o balanço do mês
- Importar extratos em CSV (conta) e faturas em PDF (cartão) do Banco do Brasil e do Mercado Pago, sem duplicar
- Separar transferências entre contas próprias e pagamentos de fatura, que não são gastos
- Categorizar gastos e receitas, aprendendo com as suas escolhas
- Analisar evolução mensal, categorias, estabelecimentos e parcelas futuras
- Guardar os dados em um banco SQLite local

## Como executar

Você precisa do [Git](https://git-scm.com) e do [uv](https://docs.astral.sh/uv/), que instala a versão certa do Python e as dependências.

**1. Instale o uv** e abra um novo terminal:

```bash
# macOS e Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**2. Baixe e rode o projeto** (os comandos são iguais em todos os sistemas):

```bash
git clone https://github.com/Tiago810/Financas-pessoais.git
cd Financas-pessoais
uv run financas
```

O app pede o mês, no formato `AAAA-MM`. Os dados ficam em `FinancasPessoais/financas.db`, na sua pasta de usuário, fora do projeto.

Para experimentar sem mexer nos seus dados, use outra pasta:

```bash
# macOS e Linux
FINANCAS_PASTA=/tmp/financas-teste uv run financas
```

```powershell
# Windows (PowerShell); vale até fechar o terminal
$env:FINANCAS_PASTA = "$env:TEMP\financas-teste"
uv run financas
```

## Importar extratos e faturas

```bash
uv run financas importar extrato.csv fatura.pdf
```

Dá para passar vários arquivos ou uma pasta inteira, com as subpastas:

```bash
uv run financas verificar PASTA        # testa a leitura, sem gravar nada
uv run financas importar --sim PASTA   # não pergunta quando a soma confere
```

O relatório do `verificar` não mostra nomes nem valores dos lançamentos, só os nomes dos arquivos. Ele também aponta meses faltando e arquivos repetidos.

O app mostra um resumo e só grava depois da sua confirmação. Para experimentar, use os arquivos fictícios de `exemplos/`.

Se o PDF tiver senha, o app pergunta e não a guarda. As compras do cartão entram no mês de vencimento da fatura.

Se o arquivo não for reconhecido, veja a estrutura dele:

```bash
uv run financas inspecionar arquivo
```

Esse comando troca letras por `X` e números por `9`. Confira a saída antes de compartilhar.

Quando um Pix sai do cartão ou paga outra fatura, o mesmo dinheiro aparece em mais de um arquivo. O app encontra esses pares e pergunta, para o gasto não ser contado duas vezes. Por isso, importe o extrato e as faturas do mesmo período. Se você interromper a importação, retome essas perguntas com `uv run financas transferencias`.

> **Validados com arquivos reais:** extrato da conta do Banco do Brasil e faturas dos dois cartões. O extrato da conta do Mercado Pago ainda não. Se a soma não bater com o total declarado, o app recusa o arquivo.

## Categorias

O app categoriza sozinho o que reconhece, como juros, farmácias e assinaturas. Para completar o resto:

```bash
uv run financas categorizar
```

Ele pergunta uma vez por estabelecimento, do maior valor para o menor, e usa a resposta nos próximos lançamentos do mesmo lugar. Para corrigir uma categoria, use "Alterar" no menu.

## Análise

Abra `notebooks/analise.py` no VS Code, com a extensão Jupyter, e clique em **Run Cell** em cada bloco. Se ele pedir um kernel, escolha o Python da pasta `.venv`.

Por padrão, a análise usa dados fictícios. Para usar os seus, troque `DEMONSTRACAO = True` por `False`. O arquivo é `.py`, e não `.ipynb`, para que os resultados nunca sejam gravados nele e acabem no Git.

## Testes

```bash
uv run pytest
```

A cada pull request, os testes também rodam no Windows pelo GitHub Actions. No macOS, eles rodam antes de cada commit, no computador de desenvolvimento.

## Como digitar valores

`1000`, `2500,75`, `2.500,75` e `187.50` são aceitos. Um ponto seguido de três dígitos é separador de milhar: `2.500` vale dois mil e quinhentos.

## Como o código está dividido

| Arquivo em `src/financas/` | Responsabilidade |
|---|---|
| `cli.py` | Menus e perguntas no terminal |
| `regras.py` | O que é uma transação e como calcular o balanço |
| `banco.py` | Gravar e ler no SQLite |
| `conversao.py` | Transformar texto em centavos, datas e meses, e vice-versa |
| `perguntas.py` | Perguntar no terminal até a resposta ser válida |
| `categorias.py` | Regras de categoria e aprendizado com as suas escolhas |
| `analise.py` | Cálculos da análise, em Pandas |
| `graficos.py` | Gráficos da análise |
| `demonstracao.py` | Gerar dados fictícios para a análise |
| `importadores/` | Ler o arquivo de cada banco |
| `arquivos.py` | Pastas, senhas e verificação sem gravar |
| `importacao.py` | Separar o que é novo, repetido ou suspeito |
| `inspecao.py` | Mostrar a estrutura de um arquivo sem revelar os dados |

## Próximas etapas

1. ~~Ambiente, testes e documentação~~
2. ~~Corrigir os erros conhecidos~~
3. ~~Reorganizar o código e o banco de dados~~
4. ~~Importar extratos e faturas do Banco do Brasil e do Mercado Pago~~
5. ~~Categorias e análise exploratória~~
6. Machine learning para sugerir categorias

Detalhes no [documento de design](docs/superpowers/specs/2026-12-22-importacao-e-analise-design.md).

## Privacidade

Os dados ficam só no seu computador. O Git ignora bancos de dados, extratos e faturas, exceto os arquivos fictícios em `exemplos/`.

## Autor

Tiago Campos, estudante de Ciência de Dados na UFSC
