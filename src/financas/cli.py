"""Menus e perguntas no terminal. Não contém SQL nem regras de cálculo."""

import argparse
import sqlite3
import sys
from dataclasses import replace
from datetime import date
from getpass import getpass
from pathlib import Path

from financas import banco
from financas.arquivos import Senhas, encontrar_arquivos, verificar
from financas.categorias import agrupar_pendentes, categorizar, somar_despesas
from financas.conversao import converter_mes, formatar_centavos, formatar_data, mes_da_data
from financas.cli_importacao import confirmar_transferencias, descrever, importar
from financas.importadores import ErroDeLeitura
from financas.inspecao import inspecionar
from financas.perguntas import (
    Encerrar,
    exibir_categorias,
    exibir_menu,
    perguntar,
    perguntar_categoria,
    perguntar_data,
    perguntar_descricao,
    perguntar_opcao,
    perguntar_valor,
)
from financas.regras import Transacao, resumir

PLURAL = {"receita": "receitas", "despesa": "despesas", "transferencia": "transferências"}


# --- Lançamentos ---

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
    categorizar(conexao)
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
    descricao = t.descricao
    if t.importacao_id is None:  # a descrição do banco é preservada para a análise e o ML
        descricao = perguntar_descricao(f"Descrição ({t.descricao}): ", atual=t.descricao)
    valor = perguntar_valor(f"Valor ({formatar_centavos(abs(t.valor_centavos))}): ", atual=abs(t.valor_centavos))
    data = perguntar_data(f"Data ({formatar_data(t.data)}): ", mes, atual=t.data)
    print()
    exibir_categorias(tipo)
    try:
        categoria = perguntar_categoria(f"Categoria ({t.categoria or 'nenhuma'}): ", tipo, atual=t.categoria)
    except Encerrar:
        categoria = t.categoria
    banco.atualizar(conexao, replace(
        t,
        descricao=descricao,
        categoria=categoria,
        categoria_origem=t.categoria_origem if categoria == t.categoria else "manual",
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


def marcar_transferencia(conexao: sqlite3.Connection, tipo: str, mes: str) -> None:
    t = escolher(conexao, tipo, mes, "marcar como transferência")
    if t is not None:
        banco.atualizar(conexao, replace(t, tipo="transferencia"))
        print("\nMarcado como transferência: não entra mais no balanço.")


def desfazer_transferencia(conexao: sqlite3.Connection, tipo: str, mes: str) -> None:
    t = escolher(conexao, tipo, mes, "desfazer")
    if t is not None:
        novo_tipo = "receita" if t.valor_centavos > 0 else "despesa"
        banco.atualizar(conexao, replace(t, tipo=novo_tipo))
        print(f"\nO lançamento voltou a ser {novo_tipo}.")


def modificar(conexao: sqlite3.Connection, tipo: str, mes: str) -> None:
    if tipo == "transferencia":
        opcao = exibir_menu("Voltar a ser receita ou despesa", "Excluir transferência", "Voltar")
        acoes = {1: desfazer_transferencia, 2: excluir}
    else:
        opcao = exibir_menu(
            f"Adicionar {tipo}", f"Alterar {tipo}", f"Excluir {tipo}", "Marcar como transferência", "Voltar"
        )
        acoes = {1: adicionar, 2: alterar, 3: excluir, 4: marcar_transferencia}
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
    por_categoria = somar_despesas(transacoes)
    if por_categoria:
        print("\nDespesas por categoria:\n")
        for categoria, total in por_categoria:
            print(f"{categoria}: {formatar_centavos(total)}")
    transferencias = [t for t in transacoes if t.tipo == "transferencia"]
    if transferencias:
        print("\nTransferências (não entram no balanço):\n")
        for t in transferencias:
            print(descrever(t))


# --- Categorias ---

def completar_categorias(conexao: sqlite3.Connection) -> None:
    """Pergunta uma vez por estabelecimento; a resposta vale para todos os lançamentos dele."""
    categorizar(conexao)
    grupos = agrupar_pendentes(banco.listar_sem_categoria(conexao))
    if grupos:
        print("Digite o número da categoria, Enter para pular ou 0 para encerrar.")
    for posicao, grupo in enumerate(grupos, start=1):
        print(f"\n[{posicao}/{len(grupos)}] {grupo.tipo}: {grupo.nome}")
        for t in grupo.transacoes[:3]:
            print(f"  {descrever(t)}")
        if len(grupo.transacoes) > 3:
            print(f"  ... e mais {len(grupo.transacoes) - 3}")
        exibir_categorias(grupo.tipo)
        try:
            categoria = perguntar_categoria("Categoria: ", grupo.tipo)
        except Encerrar:
            break
        if categoria:
            banco.definir_categoria(conexao, [t.id for t in grupo.transacoes], categoria, "manual")
    pendentes = len(banco.listar_sem_categoria(conexao))
    print(f"\n{pendentes} lançamentos sem categoria." if pendentes else "\nTudo categorizado.")


# --- Programa ---

def principal(argumentos: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="financas", description="Sem comando, abre o menu.")
    comandos = parser.add_subparsers(dest="comando", title="comandos")
    comando = comandos.add_parser("importar", help="importa extratos em CSV e faturas em PDF")
    comando.add_argument("arquivos", nargs="+", type=Path, help="arquivos ou pastas")
    comando.add_argument("--sim", action="store_true", help="não pergunta sobre arquivos em que a soma confere")
    comando = comandos.add_parser("verificar", help="testa a leitura dos arquivos, sem gravar nem mostrar dados")
    comando.add_argument("arquivos", nargs="+", type=Path, help="arquivos ou pastas")
    comando = comandos.add_parser("inspecionar", help="mostra a estrutura de um arquivo, sem revelar os dados")
    comando.add_argument("arquivo", type=Path)
    comandos.add_parser("transferencias", help="procura o mesmo dinheiro em contas diferentes")
    comandos.add_parser("categorizar", help="completa as categorias que faltam")
    opcoes = parser.parse_args(argumentos)

    if opcoes.comando == "inspecionar":
        try:
            print(inspecionar(opcoes.arquivo, pedir_senha=getpass))
        except (ErroDeLeitura, OSError) as erro:
            sys.exit(f"Não foi possível ler {opcoes.arquivo}: {erro}")
        return

    arquivos: list[Path] = []
    if opcoes.comando in ("importar", "verificar"):
        arquivos, ignorados = encontrar_arquivos(opcoes.arquivos)
        if not arquivos:
            sys.exit("Nenhum arquivo CSV ou PDF encontrado.")
        if ignorados:
            quantos = "1 ignorado" if len(ignorados) == 1 else f"{len(ignorados)} ignorados"
            print(f"{quantos} por não ser CSV nem PDF: {', '.join(x.name for x in ignorados)}\n")
    senhas = Senhas(getpass)
    if opcoes.comando == "verificar":
        if not verificar(arquivos, senhas, avisar=lambda linha: print(linha, flush=True)):
            sys.exit(1)
        return

    caminho = banco.caminho_padrao()
    try:
        conexao = banco.abrir(caminho)
    except (sqlite3.Error, OSError) as erro:
        sys.exit(f"Não foi possível abrir {caminho}: {erro}")
    try:
        if opcoes.comando == "importar":
            if not importar(conexao, arquivos, senhas, sem_perguntar=opcoes.sim):
                sys.exit(1)
        elif opcoes.comando == "transferencias":
            if not confirmar_transferencias(conexao, banco.listar_todas(conexao)):
                print("Nenhuma transferência pendente.")
        elif opcoes.comando == "categorizar":
            completar_categorias(conexao)
        else:
            usar(conexao)
    except sqlite3.Error as erro:
        sys.exit(f"Erro no banco de dados: {erro}")
    finally:
        conexao.close()


def usar(conexao: sqlite3.Connection) -> None:
    erro_mes = "Mês inválido, use o formato AAAA-MM."
    mes_atual = mes_da_data(date.today())
    mes = perguntar(f"Digite o mês, no formato AAAA-MM (Enter para {mes_atual}): ", converter_mes, erro_mes, mes_atual)
    while True:
        print(f"\nMês selecionado: {mes}\n")
        opcao = exibir_menu(
            "Exibir balanço do mês",
            "Modificar receitas",
            "Modificar despesas",
            "Modificar transferências",
            "Alterar mês",
            "Encerrar programa",
        )
        try:
            if opcao == 1:
                exibir_balanco(conexao, mes)
            elif opcao == 2:
                modificar(conexao, "receita", mes)
            elif opcao == 3:
                modificar(conexao, "despesa", mes)
            elif opcao == 4:
                modificar(conexao, "transferencia", mes)
            elif opcao == 5:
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
