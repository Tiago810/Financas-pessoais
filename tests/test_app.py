"""Uso do app do começo ao fim, incluindo os bugs corrigidos na etapa 2."""

# (2) rendimentos ou (3) despesas > (1) adicionar > descrição > valor
SALARIO = ("2", "1", "Salário", "2500")
ALUGUEL = ("3", "1", "Aluguel", "1000")


# --- Uso normal ---

def test_registra_e_calcula_balanco(app):
    saida = app.usar(*SALARIO, *ALUGUEL, "1")
    assert "Salário: R$2500.00" in saida
    assert "Balanço final: R$1500.00" in saida


def test_dados_continuam_apos_reabrir(app):
    app.usar(*SALARIO, *ALUGUEL)
    assert "Balanço final: R$1500.00" in app.usar("1")


def test_altera_lancamento(app):
    app.usar(*SALARIO)
    app.usar("2", "2", "1", "Bolsa", "700,50", "2026-07")
    assert app.linhas("rendimentos") == [("Bolsa", 700.5, "2026-07")]


def test_exclui_lancamento(app):
    app.usar(*SALARIO)
    app.usar("2", "3", "1")
    assert app.linhas("rendimentos") == []


# --- Menus ---

def test_letra_no_menu_principal_pede_de_novo(app):
    assert "Opção inválida" in app.usar("abc")


def test_letra_no_menu_nao_repete_a_acao_anterior(app):
    saida = app.usar(*SALARIO, *ALUGUEL, "1", "abc")
    assert saida.count("Balanço final") == 1


def test_aceita_opcao_valida_depois_de_uma_invalida(app):
    assert "Sem informações" in app.usar("9", "1")


def test_letra_no_submenu_pede_de_novo(app):
    assert "Opção inválida" in app.usar("2", "abc", "4")


def test_id_invalido_pede_de_novo(app):
    app.usar(*SALARIO)
    app.usar("2", "3", "x", "99", "1")
    assert app.linhas("rendimentos") == []


def test_zero_cancela_a_exclusao(app):
    app.usar(*SALARIO)
    app.usar("2", "3", "0")
    assert len(app.linhas("rendimentos")) == 1


# --- Balanço ---

def test_balanco_so_com_receita(app):
    assert "Balanço final: R$2500.00" in app.usar(*SALARIO, "1")


def test_balanco_so_com_despesa(app):
    assert "Balanço final: R$-1000.00" in app.usar(*ALUGUEL, "1")


# --- Dados digitados ---

def test_descricao_com_virgula(app):
    app.usar("3", "1", "Pão, leite e café", "18,75")
    assert app.linhas("despesas") == [("Pão, leite e café", 18.75, "2026-06")]


def test_valor_invalido_pede_de_novo(app):
    app.usar("3", "1", "Aluguel", "abc", "1000")
    assert app.linhas("despesas") == [("Aluguel", 1000.0, "2026-06")]


def test_descricao_vazia_pede_de_novo(app):
    app.usar("3", "1", "  ", "Aluguel", "1000")
    assert app.linhas("despesas") == [("Aluguel", 1000.0, "2026-06")]


def test_alterar_com_enter_mantem_o_que_ja_existe(app):
    app.usar(*SALARIO)
    app.usar("2", "2", "1", "", "2600", "")
    assert app.linhas("rendimentos") == [("Salário", 2600.0, "2026-06")]


def test_alterar_com_mes_invalido_pede_de_novo(app):
    app.usar(*SALARIO)
    app.usar("2", "2", "1", "", "", "julho", " 2026-7 ")
    assert app.linhas("rendimentos") == [("Salário", 2500.0, "2026-07")]


def test_mes_sem_zero_e_o_mesmo_mes(app):
    app.usar(*SALARIO)
    r = app.executar("teste", "2026-6", "1", "5")
    assert "Balanço final: R$2500.00" in r.stdout


def test_trocar_de_mes_tambem_padroniza(app):
    app.usar("4", "2026-7", *SALARIO)
    assert app.linhas("rendimentos") == [("Salário", 2500.0, "2026-07")]


# --- Banco de dados ---

def test_nome_de_banco_vazio_pede_de_novo(app):
    r = app.executar("", "teste", "2026-06", "5")
    assert r.returncode == 0, r.stderr
    assert not (app.pasta / ".db").exists()


def test_banco_em_pasta_inexistente_pede_de_novo(app):
    r = app.executar("nao_existe/teste", "teste", "2026-06", "5")
    assert r.returncode == 0, r.stderr
    assert "Não foi possível abrir" in r.stdout


def test_arquivo_que_nao_e_banco_pede_de_novo(app):
    (app.pasta / "notas.db").write_text("isto não é um banco de dados" * 50, encoding="utf-8")
    r = app.executar("notas", "teste", "2026-06", "5")
    assert r.returncode == 0, r.stderr
    assert "Não foi possível abrir" in r.stdout


def test_valor_de_texto_antigo_pode_ser_excluido(app):
    """A versão anterior aceitava `abc` como valor, e a listagem quebrava."""
    app.usar()
    app.sql("INSERT INTO despesas (descricao, valor, mes) VALUES ('Erro', 'abc', '2026-06')")
    assert "valor inválido" in app.usar("3", "3", "1")
    assert app.linhas("despesas") == []


# --- Encerramento ---

def test_fim_da_entrada_encerra_sem_erro(app):
    r = app.executar("teste", "2026-06")
    assert r.returncode == 0, r.stderr
    assert "Traceback" not in r.stderr


def test_erro_do_banco_volta_ao_menu(app, monkeypatch, capsys):
    """Simula o banco mudar com o app aberto, por exemplo pelo DBeaver."""
    import financas_pessoais

    respostas = iter(["teste", "2026-06", "1", "5"])

    def digitar(_mensagem=""):
        resposta = next(respostas)
        if resposta == "1":
            app.sql("DROP TABLE rendimentos")
        return resposta

    monkeypatch.chdir(app.pasta)
    monkeypatch.setattr("builtins.input", digitar)
    financas_pessoais.principal()

    assert "Erro no banco de dados" in capsys.readouterr().out
