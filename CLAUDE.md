# Finanças Pessoais: instruções para o Claude

App de finanças no terminal (Python e SQLite). Serve para uso pessoal e para o Tiago aprender a trabalhar com IA: ele precisa entender e saber explicar tudo o que entra no projeto.

Design e planos: `docs/superpowers/`. Leia o design antes de propor mudanças.

## Comandos

- App: `uv run financas_pessoais.py`
- Testes: `uv run pytest`
- Nova dependência: `uv add <pacote>`; de desenvolvimento, `uv add --dev <pacote>`

## Forma de trabalho

- Responda em português do Brasil, de forma direta.
- Explique a lógica e as alternativas antes de escrever código.
- Uma branch e um PR por etapa; uma tarefa por vez.
- Correção de bug começa por um teste que falha.
- Diga o que foi testado e o que não foi.
- Commit, push e merge são do Tiago.

## Regras do código

- Python 3.12+; precisa funcionar no macOS e no Windows.
- Use `pathlib` para caminhos e informe a codificação ao abrir arquivos.
- SQL sempre com parâmetros (`?`); nunca monte SQL com texto digitado.
- Nomes e mensagens em português.

## Regras dos dados (a partir da etapa 3)

- Dinheiro em centavos, como inteiro.
- Pagamento de fatura e Pix entre contas próprias são transferências, não despesas.
- Se o total do arquivo não bater, não grave nada.
- Reimportar um arquivo não pode duplicar lançamentos.

## Nunca

- Ler, pedir ou versionar extratos, faturas ou bancos reais. Use só dados fictícios.
- Gravar senhas ou tokens.
- Usar `git push --force` ou reescrever commits já enviados.
- Copiar código de projetos sem licença.

## Regras do Tiago

- Autonimia do projeto é do Claude, pedir ao Tiago só o que não conseguir sozinho, ou que for expecificado em outra regra.