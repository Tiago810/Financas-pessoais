# Finanças Pessoais

Controle financeiro pessoal no terminal, em Python e SQLite.

Comecei este projeto para praticar programação sem usar IA. Agora ele também serve para treinar desenvolvimento com o Claude: especificar, revisar e testar cada mudança. O objetivo final é importar extratos bancários e usar os dados em análise exploratória e machine learning.

## O que já funciona

- Registrar, alterar e excluir receitas e despesas por mês
- Exibir o balanço do mês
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
uv run financas_pessoais.py
```

O app pede um nome para o banco de dados e o mês, no formato `AAAA-MM`. O banco é criado na pasta em que você executou o comando.

## Testes

```bash
uv run pytest
```

A cada pull request, os testes também rodam no macOS e no Windows pelo GitHub Actions.

## Limitações conhecidas

- Letras ou números fora das opções do menu podem encerrar ou travar o programa.
- Use ponto nos centavos: `Mercado,187.50`. A vírgula separa o nome do valor.
- O balanço só aparece se o mês tiver receitas **e** despesas.

A correção é a próxima etapa.

## Próximas etapas

1. ~~Ambiente, testes e documentação~~
2. Corrigir os erros conhecidos
3. Reorganizar o código e o banco de dados
4. Importar extratos e faturas do Banco do Brasil e do Mercado Pago
5. Categorias e análise exploratória
6. Machine learning para sugerir categorias

Detalhes no [documento de design](docs/superpowers/specs/2026-12-22-importacao-e-analise-design.md).

## Privacidade

Os dados ficam só no seu computador. O Git ignora bancos de dados, extratos e faturas, exceto os arquivos fictícios em `exemplos/`.

## Autor

Tiago Campos, estudante de Ciência de Dados na UFSC
