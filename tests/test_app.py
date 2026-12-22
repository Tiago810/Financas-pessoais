"""Uso do app do começo ao fim."""

import sqlite3
from datetime import date

from financas import banco
from financas.regras import Transacao

# (2) receitas ou (3) despesas > (1) adicionar > descrição > valor > data
SALARIO = ("2", "1", "Salário", "2500", "5")
ALUGUEL = ("3", "1", "Aluguel", "1000", "10")

LINHA_SALARIO = ("receita", "Salário", 250000, "2026-06-05", "2026-06")
LINHA_ALUGUEL = ("despesa", "Aluguel", -100000, "2026-06-10", "2026-06")


# --- Uso normal ---

def test_registra_e_calcula_balanco(app):
    saida = app.usar(*SALARIO, *ALUGUEL, "1")
    assert "05/06/2026  Salário: R$ 2.500,00" in saida
    assert "Balanço final: R$ 1.500,00" in saida
    assert app.linhas() == [LINHA_SALARIO, LINHA_ALUGUEL]


def test_dados_continuam_apos_reabrir(app):
    app.usar(*SALARIO, *ALUGUEL)
    assert "Balanço final: R$ 1.500,00" in app.usar("1")


def test_altera_lancamento(app):
    app.usar(*SALARIO)
    app.usar("2", "2", "1", "Bolsa", "700,50", "10/07/2026", "")
    assert app.linhas() == [("receita", "Bolsa", 70050, "2026-07-10", "2026-07")]


def test_alterar_valor_de_despesa_continua_sendo_saida(app):
    app.usar(*ALUGUEL)
    app.usar("3", "2", "1", "", "1200", "", "")
    assert app.linhas() == [("despesa", "Aluguel", -120000, "2026-06-10", "2026-06")]


def test_exclui_lancamento(app):
    app.usar(*SALARIO)
    app.usar("2", "3", "1")
    assert app.linhas() == []


def test_receita_nao_aparece_na_lista_de_despesas(app):
    app.usar(*SALARIO)
    assert "Sem despesas para excluir" in app.usar("3", "3")


# --- Menus ---

def test_letra_no_menu_principal_pede_de_novo(app):
    assert "Opção inválida" in app.usar("abc")


def test_letra_no_menu_nao_repete_a_acao_anterior(app):
    assert app.usar(*SALARIO, *ALUGUEL, "1", "abc").count("Balanço final") == 1


def test_aceita_opcao_valida_depois_de_uma_invalida(app):
    assert "Sem informações" in app.usar("9", "1")


def test_letra_no_submenu_pede_de_novo(app):
    assert "Opção inválida" in app.usar("2", "abc", "5")


def test_id_invalido_pede_de_novo(app):
    app.usar(*SALARIO)
    app.usar("2", "3", "x", "99", "1")
    assert app.linhas() == []


def test_zero_cancela_a_exclusao(app):
    app.usar(*SALARIO)
    app.usar("2", "3", "0")
    assert app.linhas() == [LINHA_SALARIO]


# --- Balanço ---

def test_balanco_so_com_receita(app):
    assert "Balanço final: R$ 2.500,00" in app.usar(*SALARIO, "1")


def test_balanco_so_com_despesa(app):
    assert "Balanço final: -R$ 1.000,00" in app.usar(*ALUGUEL, "1")


def test_centavos_somam_sem_erro_de_arredondamento(app):
    centavos = ("2", "1", "Troco", "0,10", "1")
    assert "Balanço final: R$ 0,30" in app.usar(*centavos * 3, "1")


def test_marcar_como_transferencia_tira_do_balanco(app):
    app.usar(*SALARIO, *ALUGUEL)
    saida = app.usar("3", "4", "2", "1")
    assert "Balanço final: R$ 2.500,00" in saida
    assert "Transferências (não entram no balanço)" in saida


def test_desfazer_transferencia_volta_ao_tipo_pelo_sinal(app):
    app.usar(*SALARIO, *ALUGUEL)
    app.usar("2", "4", "1", "3", "4", "2")
    app.usar("4", "1", "1", "4", "1", "2")
    assert app.linhas() == [LINHA_SALARIO, LINHA_ALUGUEL]


def test_excluir_transferencia(app):
    app.usar(*ALUGUEL)
    app.usar("3", "4", "1", "4", "2", "1")
    assert app.linhas() == []


# --- Dados digitados ---

def test_descricao_com_virgula(app):
    app.usar("3", "1", "Pão, leite e café", "18,75", "2")
    assert app.linhas() == [("despesa", "Pão, leite e café", -1875, "2026-06-02", "2026-06")]


def test_dados_invalidos_pedem_de_novo(app):
    app.usar("3", "1", "  ", "Aluguel", "abc", "1000", "31", "10")
    assert app.linhas() == [LINHA_ALUGUEL]


def test_data_em_outro_mes_vai_para_o_mes_dela(app):
    app.usar("3", "1", "Aluguel", "1000", "10/07/2026")
    assert app.linhas() == [("despesa", "Aluguel", -100000, "2026-07-10", "2026-07")]


def test_alterar_com_enter_mantem_o_que_ja_existe(app):
    app.usar(*SALARIO)
    app.usar("2", "2", "1", "", "", "", "")
    assert app.linhas() == [LINHA_SALARIO]


def test_alterar_estorno_do_cartao_mantem_a_fatura_e_o_sinal(app):
    """Compra de maio, cobrada na fatura de junho: mudar a data não muda a fatura."""
    conexao = banco.abrir(app.banco)
    banco.inserir(conexao, Transacao("mp_cartao", date(2026, 5, 20), "2026-06", "Estorno", 3000, "despesa"))
    conexao.close()
    app.usar("3", "2", "1", "", "35", "21/05/2026", "")
    assert app.linhas() == [("despesa", "Estorno", 3500, "2026-05-21", "2026-06")]


def test_mes_sem_zero_e_o_mesmo_mes(app):
    app.usar(*SALARIO)
    assert "Balanço final: R$ 2.500,00" in app.executar("2026-6", "1", "6").stdout


def test_trocar_de_mes(app):
    app.usar("5", "2026-7", *SALARIO)
    assert app.linhas() == [("receita", "Salário", 250000, "2026-07-05", "2026-07")]


def test_enter_no_mes_usa_o_mes_atual(app):
    r = app.executar("", "6")
    assert r.returncode == 0, r.stderr
    assert "Mês inválido" not in r.stdout
    assert "Programa encerrado." not in r.stdout


# --- Banco de dados ---

def test_arquivo_que_nao_e_banco_mostra_o_erro(app):
    app.banco.write_text("isto não é um banco de dados" * 50, encoding="utf-8")
    r = app.executar()
    assert r.returncode == 1
    assert "Não foi possível abrir" in r.stderr
    assert "Traceback" not in r.stderr


def test_erro_do_banco_volta_ao_menu(app, monkeypatch, capsys):
    """Simula o banco mudar com o app aberto, por exemplo pelo DBeaver."""
    from financas import cli

    respostas = iter(["2026-06", "1", "6"])

    def digitar(_mensagem=""):
        resposta = next(respostas)
        if resposta == "1":
            outra = sqlite3.connect(app.banco)
            outra.execute("DROP TABLE transacoes")
            outra.close()
        return resposta

    monkeypatch.setenv("FINANCAS_PASTA", str(app.pasta))
    monkeypatch.setattr("builtins.input", digitar)
    cli.principal([])

    assert "Erro no banco de dados" in capsys.readouterr().out


# --- Encerramento ---

def test_fim_da_entrada_encerra_sem_erro(app):
    r = app.executar("2026-06")
    assert r.returncode == 0, r.stderr
    assert "Programa encerrado." in r.stdout
