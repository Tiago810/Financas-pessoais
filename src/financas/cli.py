"""Menus e perguntas no terminal. Não contém SQL nem regras de cálculo."""

import argparse
import os
import sqlite3
import sys
from dataclasses import replace
from datetime import date, timedelta
from getpass import getpass
from pathlib import Path

from financas import banco
from financas.categorias import agrupar_pendentes, categorizar, somar_despesas
from financas.conversao import converter_mes, formatar_centavos, formatar_data, mes_da_data
from financas.importacao import ArquivoJaImportado, Preparo, gravar, preparar
from financas.importadores import ErroDeLeitura
from financas.inspecao import inspecionar
from financas.perguntas import (
    Encerrar,
    confirmar,
    exibir_categorias,
    exibir_menu,
    perguntar,
    perguntar_categoria,
    perguntar_data,
    perguntar_descricao,
    perguntar_opcao,
    perguntar_valor,
)
from financas.regras import Transacao, e_cartao, encontrar_pares, resumir

PLURAL = {"receita": "receitas", "despesa": "despesas", "transferencia": "transferências"}
CONTAS = {
    "bb_conta": "Banco do Brasil (conta)",
    "bb_cartao": "Banco do Brasil (cartão)",
    "mp_conta": "Mercado Pago (conta)",
    "mp_cartao": "Mercado Pago (cartão)",
}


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


# --- Importação ---

def importar(conexao: sqlite3.Connection, arquivos: list[Path]) -> bool:
    """Importa um arquivo por vez. Devolve False se algum não pôde ser lido."""
    sem_erros = True
    for caminho in arquivos:
        print(f"\n{caminho.name}")
        try:
            preparo = preparar(conexao, caminho, pedir_senha=getpass)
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
            confirmar_importacao(conexao, preparo)
    return sem_erros


def confirmar_importacao(conexao: sqlite3.Connection, preparo: Preparo) -> None:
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

    incluir_suspeitas = False
    if preparo.suspeitas:
        print("\nEstes podem já estar no banco, com outra descrição:")
        for t in preparo.suspeitas:
            print(f"  {descrever(t)}")
        incluir_suspeitas = confirmar("Importar estes também?")

    quantidade = len(preparo.novas) + (len(preparo.suspeitas) if incluir_suspeitas else 0)
    if quantidade == 0:
        print("Nada novo para importar.")
        return
    if not confirmar(f"\nImportar {quantidade} lançamentos?"):
        print("Importação cancelada.")
        return
    gravadas = gravar(conexao, preparo, incluir_suspeitas)
    print(f"{len(gravadas)} lançamentos importados.")
    confirmar_transferencias(conexao, gravadas)
    print(f"\n{categorizar(conexao)} lançamentos categorizados automaticamente.")
    if pendentes := banco.listar_sem_categoria(conexao):
        print(f"{len(pendentes)} sem categoria. Para completar: uv run financas categorizar")


def confirmar_transferencias(conexao: sqlite3.Connection, gravadas: list[Transacao]) -> None:
    um_dia = timedelta(days=1)
    datas = [t.data for t in gravadas]
    vizinhas = banco.listar_importadas(conexao, None, min(datas) - um_dia, max(datas) + um_dia)
    for par in encontrar_pares(gravadas, vizinhas):
        print("\nParece o mesmo dinheiro passando de um lugar para outro:")
        for t in par:
            print(f"  {CONTAS[t.conta]}: {formatar_data(t.data)}  {t.descricao}: {formatar_centavos(t.valor_centavos)}")
        if confirmar("É uma transferência entre suas contas e cartões?"):
            for t in par:
                banco.atualizar(conexao, replace(t, tipo="transferencia"))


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

def caminho_do_banco() -> Path:
    """Fica fora do projeto, para dados reais nunca chegarem perto do Git."""
    pasta = os.environ.get("FINANCAS_PASTA")
    return (Path(pasta) if pasta else Path.home() / "FinancasPessoais") / "financas.db"


def principal(argumentos: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="financas", description="Sem comando, abre o menu.")
    comandos = parser.add_subparsers(dest="comando", title="comandos")
    comando = comandos.add_parser("importar", help="importa extratos em CSV e faturas em PDF")
    comando.add_argument("arquivos", nargs="+", type=Path)
    comando = comandos.add_parser("inspecionar", help="mostra a estrutura de um arquivo, sem revelar os dados")
    comando.add_argument("arquivo", type=Path)
    comandos.add_parser("categorizar", help="completa as categorias que faltam")
    opcoes = parser.parse_args(argumentos)

    if opcoes.comando == "inspecionar":
        try:
            print(inspecionar(opcoes.arquivo, pedir_senha=getpass))
        except (ErroDeLeitura, OSError) as erro:
            sys.exit(f"Não foi possível ler {opcoes.arquivo}: {erro}")
        return

    caminho = caminho_do_banco()
    try:
        conexao = banco.abrir(caminho)
    except (sqlite3.Error, OSError) as erro:
        sys.exit(f"Não foi possível abrir {caminho}: {erro}")
    try:
        if opcoes.comando == "importar":
            if not importar(conexao, opcoes.arquivos):
                sys.exit(1)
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
