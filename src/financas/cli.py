"""Menus e perguntas no terminal. Não contém SQL nem regras de cálculo."""

import os
import sqlite3
import sys
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import date
from pathlib import Path

from financas import banco
from financas.conversao import (
    converter_centavos,
    converter_data,
    converter_mes,
    converter_texto,
    formatar_centavos,
    formatar_data,
    mes_da_data,
)
from financas.regras import Transacao, resumir

PLURAL = {"receita": "receitas", "despesa": "despesas"}


# --- Perguntas: repetem até receber uma resposta válida ---

def perguntar[T](mensagem: str, converter: Callable[[str], T], erro: str, atual: T | None = None) -> T:
    """Se `atual` for informado, Enter devolve esse valor."""
    while True:
        texto = input(mensagem)
        if atual is not None and not texto.strip():
            return atual
        try:
            return converter(texto)
        except ValueError:
            print(f"\n{erro}")


def perguntar_opcao(mensagem: str, opcoes: Iterable[int], erro: str = "Opção inválida, digite novamente.") -> int:
    def converter(texto: str) -> int:
        opcao = int(texto)
        if opcao not in opcoes:
            raise ValueError("fora das opções")
        return opcao
    return perguntar(mensagem, converter, erro)


def perguntar_descricao(mensagem: str, atual: str | None = None) -> str:
    return perguntar(mensagem, converter_texto, "A descrição não pode ficar vazia.", atual)


def perguntar_valor(mensagem: str, atual: int | None = None) -> int:
    return perguntar(mensagem, converter_centavos, "Valor inválido. Exemplos: 1000 ou 2.500,75", atual)


def perguntar_data(mensagem: str, mes: str, atual: date | None = None) -> date:
    return perguntar(
        mensagem,
        lambda texto: converter_data(texto, mes),
        "Data inválida. Digite só o dia (5) ou a data completa (05/06/2026).",
        atual,
    )


def exibir_menu(*opcoes: str) -> int:
    print(60 * "=")
    for numero, opcao in enumerate(opcoes, start=1):
        print(f"{numero}) {opcao}")
    print(60 * "=")
    return perguntar_opcao("\nDigite a opção desejada: ", range(1, len(opcoes) + 1))


# --- Lançamentos ---

def descrever(t: Transacao) -> str:
    # Na lista de despesas, o sinal negativo seria redundante.
    valor = -t.valor_centavos if t.tipo == "despesa" else t.valor_centavos
    return f"{formatar_data(t.data)}  {t.descricao}: {formatar_centavos(valor)}"


def adicionar(conexao: sqlite3.Connection, tipo: str, mes: str) -> None:
    descricao = perguntar_descricao("\nDigite a descrição: ")
    valor = perguntar_valor("Digite o valor: ")
    data = perguntar_data("Digite o dia ou a data completa: ", mes)
    banco.inserir(conexao, Transacao(
        conta="manual",
        data=data,
        mes_referencia=mes_da_data(data),
        descricao=descricao,
        valor_centavos=-valor if tipo == "despesa" else valor,
        tipo=tipo,
    ))
    print(f"\nLançamento salvo em {mes_da_data(data)}.")


def escolher(conexao: sqlite3.Connection, tipo: str, mes: str, acao: str) -> Transacao | None:
    transacoes = {t.id: t for t in banco.listar(conexao, mes, tipo)}
    if not transacoes:
        print(f"\nSem {PLURAL[tipo]} para {acao}")
        return None
    print()
    for t in transacoes.values():
        print(f"id {t.id}: {descrever(t)}")
    id_ = perguntar_opcao(
        f"\nDigite o id para {acao}, ou 0 para voltar: ", [0, *transacoes], "Id inválido, tente novamente."
    )
    return transacoes.get(id_)


def alterar(conexao: sqlite3.Connection, tipo: str, mes: str) -> None:
    t = escolher(conexao, tipo, mes, "alterar")
    if t is None:
        return
    print("\nPressione Enter para manter o dado atual.")
    descricao = perguntar_descricao(f"Descrição ({t.descricao}): ", atual=t.descricao)
    valor = perguntar_valor(f"Valor ({formatar_centavos(abs(t.valor_centavos))}): ", atual=abs(t.valor_centavos))
    data = perguntar_data(f"Data ({formatar_data(t.data)}): ", mes, atual=t.data)
    banco.atualizar(conexao, replace(
        t,
        descricao=descricao,
        valor_centavos=valor if t.valor_centavos > 0 else -valor,
        data=data,
        # No importado, o mês é o da fatura e não acompanha a data da compra.
        mes_referencia=mes_da_data(data) if t.conta == "manual" else t.mes_referencia,
    ))
    print("\nLançamento alterado.")


def excluir(conexao: sqlite3.Connection, tipo: str, mes: str) -> None:
    t = escolher(conexao, tipo, mes, "excluir")
    if t is not None:
        banco.excluir(conexao, t.id)
        print("\nLançamento excluído.")


def modificar(conexao: sqlite3.Connection, tipo: str, mes: str) -> None:
    opcao = exibir_menu(f"Adicionar {tipo}", f"Alterar {tipo}", f"Excluir {tipo}", "Voltar")
    acoes = {1: adicionar, 2: alterar, 3: excluir}
    if opcao in acoes:
        acoes[opcao](conexao, tipo, mes)


def exibir_balanco(conexao: sqlite3.Connection, mes: str) -> None:
    transacoes = banco.listar(conexao, mes)
    if not transacoes:
        print("\nSem informações no mês selecionado")
        return
    resumo = resumir(transacoes)
    for titulo, tipo, total in (("Receitas", "receita", resumo.receitas), ("Despesas", "despesa", resumo.despesas)):
        print(f"\n{titulo}:\n")
        for t in transacoes:
            if t.tipo == tipo:
                print(descrever(t))
        print(f"\nTotal: {formatar_centavos(total)}")
    print(f"\nBalanço final: {formatar_centavos(resumo.saldo)}")


# --- Programa ---

def caminho_do_banco() -> Path:
    """Fica fora do projeto, para dados reais nunca chegarem perto do Git."""
    pasta = os.environ.get("FINANCAS_PASTA")
    return (Path(pasta) if pasta else Path.home() / "FinancasPessoais") / "financas.db"


def principal() -> None:
    caminho = caminho_do_banco()
    try:
        conexao = banco.abrir(caminho)
    except (sqlite3.Error, OSError) as erro:
        sys.exit(f"Não foi possível abrir {caminho}: {erro}")
    try:
        usar(conexao)
    finally:
        conexao.close()


def usar(conexao: sqlite3.Connection) -> None:
    erro_mes = "Mês inválido, use o formato AAAA-MM."
    mes_atual = mes_da_data(date.today())
    mes = perguntar(f"Digite o mês, no formato AAAA-MM (Enter para {mes_atual}): ", converter_mes, erro_mes, mes_atual)
    while True:
        print(f"\nMês selecionado: {mes}\n")
        opcao = exibir_menu(
            "Exibir balanço do mês", "Modificar receitas", "Modificar despesas", "Alterar mês", "Encerrar programa"
        )
        try:
            if opcao == 1:
                exibir_balanco(conexao, mes)
            elif opcao == 2:
                modificar(conexao, "receita", mes)
            elif opcao == 3:
                modificar(conexao, "despesa", mes)
            elif opcao == 4:
                mes = perguntar("\nDigite o novo mês, no formato AAAA-MM: ", converter_mes, erro_mes)
            else:
                return
        except sqlite3.Error as erro:
            print(f"\nErro no banco de dados: {erro}")


def main() -> None:
    try:
        principal()
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma encerrado.")
