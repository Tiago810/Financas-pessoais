# Design: importação de extratos, análise e ML

Status: **aprovado pelo Tiago em 22/12/2026** (interface: opção A, terminal + notebooks)

## Objetivo

1. Treinar o trabalho com o Claude: especificar, delegar, revisar e verificar.
2. Ter um app de finanças que Tiago use com os próprios dados.
3. Acumular dados limpos para análise exploratória e, depois, machine learning.

**Fora do escopo:** projetos profissionais, conexão automática com bancos, app na nuvem, vários usuários.

**Seria um fracasso se:** um gasto fosse contado duas vezes sem aviso, dados reais fossem para o GitHub, ou Tiago não soubesse explicar o código.

## Restrições

- Desenvolvimento no macOS; uso pessoal no Windows 11.
- Desenvolvimento e testes só com dados fictícios. Os reais ficam no Lenovo.
- Bancos: Banco do Brasil (BB) e Mercado Pago (MP), cada um com conta e cartão.
- Entrada preferencial: CSV ou PDF.

## Abordagens de interface

| Opção | Prós | Contras |
|---|---|---|
| **A. Terminal + notebooks** (escolhida) | Aproveita o que existe; foco em dados | Menos visual |
| B. Página local (Streamlit) | Visual, boa para revisar categorias | Mais uma ferramenta para aprender agora |
| C. Só notebooks | Mais rápido para análise | Ruim para importar e corrigir no dia a dia |

A opção B pode entrar depois sem refazer o resto, porque a tela fica separada das regras.

## Formatos da primeira versão

| Origem | Arquivo | O que se sabe | Fonte |
|---|---|---|---|
| BB conta | CSV | Windows-1252; colunas Data, Lançamento, Detalhes, Nº documento, Valor, Tipo Lançamento; tem linhas de saldo; o nº do documento se repete | [1] [2] |
| BB cartão | PDF | "Lançamentos nesta fatura"; data `dd/mm` sem ano; parcela como `PARC 03/03`; "Total da Fatura" | [3] |
| MP conta | CSV antigo | `;`; bloco de saldos antes da tabela; `DD-MM-AAAA`; `1.234,56` | [4] |
| MP conta | CSV novo | `;`; cerca de 70 colunas; data ISO com fuso; `1234.56` | [4] |
| MP cartão | PDF | "Movimentações na fatura"; `dd/mm`; `Parcela 1 de 12`; termina em "Total"; o PDF só com boleto não traz compras | [3] |

Ficam para depois: OFX do BB, extratos de conta em PDF e XLSX do MP.

**Risco principal:** esses layouts vêm de projetos de terceiros, não de arquivos do Tiago. Arquivos fictícios criados a partir deles repetem as mesmas suposições: teste passando não prova que o arquivo real funciona. O formato exato de data e valor do CSV do BB também precisa ser confirmado.

**Mitigação:** comando `inspecionar`, executado por Tiago no computador dele. Mostra a estrutura do arquivo trocando letras por `X` e dígitos por `9`, preservando só os títulos conhecidos. Ele confere a saída antes de compartilhar.

## Dados

Tabela `transacoes`:

| Campo | Observação |
|---|---|
| `id` | |
| `conta` | `bb_conta`, `bb_cartao`, `mp_conta`, `mp_cartao`, `manual` |
| `data` | `AAAA-MM-DD`; no cartão, data da compra |
| `mes_referencia` | `AAAA-MM`; no cartão, mês de vencimento da fatura |
| `descricao_original` | Nunca alterada; matéria-prima do ML |
| `valor_centavos` | Inteiro; positivo entra, negativo sai |
| `tipo` | `receita`, `despesa`, `transferencia` |
| `categoria`, `categoria_origem` | Origem: `regra`, `manual` ou `modelo` |
| `parcela`, `total_parcelas` | Vazios quando não há parcelamento |
| `importacao_id`, `chave` | Rastreio e bloqueio de duplicatas |

Tabela `importacoes`: arquivo, hash, conta, período, total declarado, total lido, data.

## Regras

1. **Pagamento de fatura não é despesa.** As compras já vêm na fatura; o pagamento na conta é `transferencia`.
2. **Dinheiro entre contas próprias não é receita nem despesa.** O app sugere, Tiago confirma.
3. **Estorno** reduz a despesa; não é receita.
4. **Conferência:** quando o arquivo declara total ou saldo, a soma precisa bater. Se não bater, nada é gravado.
5. **Tudo ou nada:** cada importação é uma única transação do SQLite.
6. **Duplicatas:** a chave combina conta, data, valor, descrição, documento, parcela e a ordem entre linhas idênticas do dia. Reimportar não duplica, e duas passagens de ônibus iguais no mesmo dia são mantidas.
7. **Mesmo período em outro formato:** o app avisa e pede confirmação, porque as descrições podem mudar.
8. **Ano da compra** é deduzido do fechamento da fatura e do número da parcela.
9. **Fuso:** datas do CSV novo do MP são convertidas para o horário de São Paulo.
10. **Senha de PDF** é pedida na hora e nunca gravada.

## Estrutura

```
Financas-pessoais/
├── pyproject.toml, uv.lock     dependências
├── CLAUDE.md                   regras do projeto para o Claude
├── src/financas/
│   ├── cli.py                  menus e entrada de dados
│   ├── conversao.py            texto para centavos, datas e meses
│   ├── regras.py               tipos, duplicatas, conferência
│   ├── banco.py                SQLite
│   ├── perguntas.py            perguntas no terminal
│   ├── categorias.py           regras prontas e aprendizado com as escolhas
│   ├── cli_importacao.py       telas da importação
│   ├── arquivos.py             pastas, senhas e verificação
│   ├── importacao.py           novas, repetidas e suspeitas
│   ├── inspecao.py             estrutura do arquivo, sem os dados
│   ├── analise.py, graficos.py  cálculos e gráficos da análise
│   ├── demonstracao.py         dados fictícios para a análise
│   └── importadores/           um arquivo por formato
├── exemplos/                   extratos fictícios
├── notebooks/                  análise e ML
└── tests/
```

Python 3.12+, `uv`, `pytest`, `pdfplumber` para PDF, Pandas para análise e `scikit-learn` na última etapa.

## Dados reais e Windows

- Dados reais ficam em `FinancasPessoais/`, na pasta do usuário, **fora do repositório**.
- O `.gitignore` bloqueia `.db`, `.csv`, `.pdf`, `.ofx` e `.xlsx`, exceto em `exemplos/`.
- Notebooks são arquivos `.py` com células (`# %%`), que nunca guardam resultados. O `.gitignore` bloqueia `.ipynb`.
- Caminhos com `pathlib` e codificação explícita. Testes no GitHub Actions em Windows; no macOS, rodam localmente antes de cada commit, porque faltam máquinas macOS no GitHub (dez/2026).
- No Lenovo: clonar, `uv sync` e rodar. Os mesmos comandos nos dois sistemas.

## Análise e ML

- **Análise:** evolução mensal, categorias, estabelecimentos, dia da semana, parcelas futuras.
- **Primeiro modelo:** sugerir categoria pela descrição, a partir de cerca de 300 lançamentos rotulados ou conferidos à mão. É um ponto de partida, não um limite rígido.
- Treina só com `categoria_origem = manual`; usar previsões do próprio modelo reforçaria os erros.
- Separação por tempo: treina no passado, testa no mais recente.
- O modelo só entra se superar as regras simples.
- Os dados fictícios testam o código, não medem a qualidade do modelo.

## Etapas

| # | Entrega | Pronto quando |
|---|---|---|
| 1 | Base: `uv`, README, `CLAUDE.md`, testes no Mac e no Windows | O app atual roda nos dois sistemas |
| 2 | Correção dos bugs da `main` | Cada bug tem teste que falhava e passou |
| 3 | Novo modelo de dados e separação do código | As funções atuais operam na tabela única |
| 4 | Importação: MP conta, BB conta, MP cartão, BB cartão | Fictícios conferem; estrutura real validada com `inspecionar` |
| 5 | Categorias e análise | Notebook roda do zero com os exemplos |
| 6 | ML | Comparação com as regras em dados reais, feita por Tiago |

Cada etapa é uma branch. Tiago revisa e explica o diff antes do merge. A branch `pandas-refactor` fica como referência.

## Fontes

1. https://github.com/IFSC-ES2/projeto-app_financeiro/issues/333
2. https://github.com/Deividi-Lucas/FinPi/pull/20
3. https://github.com/fredfontes/pfm (só referência de layout; sem licença visível, nenhum código será copiado)
4. https://github.com/thiagocolen/monday-money/issues/63
