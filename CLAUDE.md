# Finanças Pessoais: instruções para o Claude

App de finanças no terminal (Python e SQLite). Serve para uso pessoal e para o Tiago aprender a trabalhar com IA: ele precisa entender e saber explicar tudo o que entra no projeto.

Design e planos: `docs/superpowers/`. Leia o design antes de propor mudanças.

## Comandos

- App: `uv run financas`; para testar, defina `FINANCAS_PASTA` com uma pasta temporária
- Importar: `uv run financas importar exemplos/bb_conta.csv`
- Verificar arquivos sem gravar: `uv run financas verificar exemplos`
- Testes: `uv run pytest`
- Nova dependência: `uv add <pacote>`; de desenvolvimento, `uv add --dev <pacote>`

## Forma de trabalho

- Responda em português do Brasil, de forma direta.
- O Claude decide sobre o projeto e altera os arquivos sem pedir permissão a cada passo.
- Ao entregar, explique o que mudou, por quê e as decisões tomadas.
- Uma branch e um PR por etapa.
- Correção de bug começa por um teste que falha.
- Diga o que foi testado e o que não foi.
- O Claude não faz commit, push nem merge: entrega os comandos prontos.
- Tiago aprova executando o commit; se reprovar, explica o motivo na conversa.

## Regras do código

- Python 3.12+; precisa funcionar no macOS e no Windows.
- Use `pathlib` para caminhos e informe a codificação ao abrir arquivos.
- Tela em `cli.py` e `cli_importacao.py`, cálculo em `regras.py`, SQL só em `banco.py`, texto em `conversao.py`.
- Banco novo: um módulo em `importadores/`, com `reconhece` e `ler`, e um exemplo fictício em `exemplos/`.
- Faturas fictícias em PDF são geradas por `uv run python tests/faturas.py`.
- Notebooks são `.py` com células `# %%`, nunca `.ipynb`: o resultado não pode ir para o Git.
- Contas da análise em `analise.py`, com teste; gráficos em `graficos.py`.
- SQL sempre com parâmetros (`?`); nunca monte SQL com texto digitado.
- Nomes e mensagens em português.

## Regras dos dados

- Dinheiro em centavos, como inteiro; positivo entra, negativo sai.
- Se a estrutura das tabelas mudar, aumente `VERSAO` em `banco.py` e escreva a migração.
- Pagamento de fatura e Pix entre contas próprias são transferências, não despesas.
- Se o total do arquivo não bater, não grave nada.
- A descrição que veio do banco nunca é alterada.
- Reimportar um arquivo não pode duplicar lançamentos.
- Só categorias escolhidas pela pessoa (origem `manual`) servem de exemplo; as automáticas, nunca.

## Nunca

- Abrir a pasta `FinancasPessoais/` do usuário.
- Ler, pedir ou versionar extratos, faturas ou bancos reais. Use só dados fictícios.
- Gravar senhas ou tokens.
- Usar `git push --force` ou reescrever commits já enviados.
- Copiar código de projetos sem licença.

## Regras do Tiago

- Autonomia do projeto é do Claude; pedir ao Tiago só o que não conseguir fazer sozinho ou o que for especificado em outra regra.
