"""Importação no terminal: resumo de cada arquivo, confirmações e transferências."""

import sqlite3
import sys
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from financas import banco
from financas.arquivos import CONTAS, Senhas
from financas.categorias import categorizar
from financas.conversao import formatar_centavos, formatar_data
from financas.importacao import ArquivoJaImportado, Preparo, gravar, preparar
from financas.importadores import ErroDeLeitura
from financas.perguntas import confirmar
from financas.regras import Transacao, e_cartao, encontrar_pares


def descrever(t: Transacao) -> str:
    # Na lista de despesas, o sinal negativo seria redundante.
    valor = -t.valor_centavos if t.tipo == "despesa" else t.valor_centavos
    return f"{formatar_data(t.data)}  {t.descricao}: {formatar_centavos(valor)}"


def importar(conexao: sqlite3.Connection, arquivos: list[Path], senhas: Senhas, sem_perguntar: bool) -> bool:
    """Importa um arquivo por vez. Devolve False se algum não pôde ser lido."""
    sem_erros = True
    gravadas: list[Transacao] = []
    for caminho in arquivos:
        print(f"\n{caminho.name}")
        try:
            preparo = preparar(conexao, caminho, senhas.para_arquivo())
        except ArquivoJaImportado:
            print("Este arquivo já foi importado.")
        except OSError as erro:
            sem_erros = False
            print(f"Não foi possível abrir {caminho}: {erro}", file=sys.stderr)
        except ErroDeLeitura as erro:
            sem_erros = False
            print(f"Não foi possível importar {caminho}: {erro}", file=sys.stderr)
            print(f'Para ver a estrutura do arquivo: uv run financas inspecionar "{caminho}"', file=sys.stderr)
        else:
            gravadas += confirmar_importacao(conexao, preparo, sem_perguntar)
    if gravadas:
        # Só no fim: um par pode estar em arquivos diferentes do mesmo lote.
        confirmar_transferencias(conexao, gravadas)
        print(f"\n{categorizar(conexao)} lançamentos categorizados automaticamente.")
        if pendentes := banco.listar_sem_categoria(conexao):
            print(f"{len(pendentes)} sem categoria. Para completar: uv run financas categorizar")
    return sem_erros


def confirmar_importacao(conexao: sqlite3.Connection, preparo: Preparo, sem_perguntar: bool) -> list[Transacao]:
    mostrar_resumo(preparo)
    incluir_suspeitas = False
    if preparo.suspeitas:
        print("\nEstes podem já estar no banco, com outra descrição:")
        for t in preparo.suspeitas:
            print(f"  {descrever(t)}")
        incluir_suspeitas = confirmar("Importar estes também?")

    quantidade = len(preparo.novas) + (len(preparo.suspeitas) if incluir_suspeitas else 0)
    if quantidade == 0:
        print("Nada novo para importar.")
        return []
    # Sem saldo para conferir, quem precisa olhar os totais é a pessoa.
    dispensa = sem_perguntar and preparo.extrato.conferido
    if not dispensa and not confirmar(f"\nImportar {quantidade} lançamentos?"):
        print("Importação cancelada.")
        return []
    gravadas = gravar(conexao, preparo, incluir_suspeitas)
    print(f"{len(gravadas)} lançamentos importados.")
    return gravadas


def mostrar_resumo(preparo: Preparo) -> None:
    i = preparo.importacao
    valores = [x.valor_centavos for x in preparo.extrato.lancamentos if not x.pagamento]
    pagamentos = sum(x.valor_centavos for x in preparo.extrato.lancamentos if x.pagamento)
    entradas, saidas = ("Estornos e descontos", "Compras e encargos") if e_cartao(i.conta) else ("Entradas", "Saídas")
    print(f"Conta: {CONTAS[i.conta]}")
    print(f"Período: {formatar_data(i.data_inicial)} a {formatar_data(i.data_final)}")
    print(f"{entradas}: {formatar_centavos(sum(v for v in valores if v > 0))}")
    print(f"{saidas}: {formatar_centavos(sum(v for v in valores if v < 0))}")
    if pagamentos:
        print(f"Pagamentos da fatura anterior: {formatar_centavos(pagamentos)} (entram como transferência)")
    if preparo.extrato.mes_referencia:
        print(f"Entra no balanço de {preparo.extrato.mes_referencia}, mês do vencimento da fatura.")
    if preparo.extrato.conferido:
        origem = "o total da fatura" if e_cartao(i.conta) else "os saldos do arquivo"
        print(f"Conferência: a soma confere com {origem}.")
    else:
        print("Conferência: o arquivo não informa saldos. Compare os totais com o app do banco.")
    if preparo.repetidas:
        print(f"Já importados antes: {len(preparo.repetidas)}")


def confirmar_transferencias(conexao: sqlite3.Connection, transacoes: list[Transacao]) -> int:
    """Pergunta sobre cada par encontrado e devolve quantos havia."""
    if not transacoes:
        return 0
    um_dia = timedelta(days=1)
    datas = [t.data for t in transacoes]
    vizinhas = banco.listar_importadas(conexao, None, min(datas) - um_dia, max(datas) + um_dia)
    pares = encontrar_pares(transacoes, vizinhas)
    for posicao, par in enumerate(pares, start=1):
        print(f"\n[{posicao}/{len(pares)}] Parece o mesmo dinheiro passando de um lugar para outro:")
        for t in par:
            print(f"  {CONTAS[t.conta]}: {formatar_data(t.data)}  {t.descricao}: {formatar_centavos(t.valor_centavos)}")
        if confirmar("É uma transferência entre suas contas e cartões?"):
            for t in par:
                banco.atualizar(conexao, replace(t, tipo="transferencia"))
    return len(pares)
