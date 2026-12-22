"""Comandos `financas importar` e `financas inspecionar`."""

from pathlib import Path

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"
BB = str(EXEMPLOS / "bb_conta.csv")
MP = str(EXEMPLOS / "mp_conta_antigo.csv")
MP_NOVO = str(EXEMPLOS / "mp_conta_novo.csv")


def tipos(app):
    return [linha[0] for linha in app.linhas()]


def test_importar_mostra_o_resumo_e_grava(app):
    r = app.executar("s", argumentos=("importar", BB))
    assert r.returncode == 0, r.stderr
    assert "Banco do Brasil (conta)" in r.stdout
    assert "05/06/2026 a 12/06/2026" in r.stdout
    assert "Entradas: R$ 2.500,00" in r.stdout
    assert "Saídas: -R$ 2.182,90" in r.stdout
    assert "confere com os saldos" in r.stdout
    assert len(app.linhas()) == 5


def test_importar_avisa_quando_nao_ha_saldo_para_conferir(app):
    assert "não informa saldos" in app.executar("n", argumentos=("importar", MP_NOVO)).stdout


def test_recusar_nao_grava_nada(app):
    r = app.executar("n", argumentos=("importar", BB))
    assert r.returncode == 0, r.stderr
    assert app.linhas() == []


def test_importar_duas_vezes_nao_duplica(app):
    app.executar("s", argumentos=("importar", BB))
    r = app.executar(argumentos=("importar", BB))
    assert "já foi importado" in r.stdout
    assert len(app.linhas()) == 5


def test_confirma_transferencia_entre_contas(app):
    r = app.executar("s", "s", "s", argumentos=("importar", BB, MP))
    assert r.returncode == 0, r.stderr
    assert "mesmo dinheiro" in r.stdout
    assert tipos(app).count("transferencia") == 5  # fatura x2, Rende Fácil e os dois lados do Pix


def test_recusa_transferencia_entre_contas(app):
    app.executar("s", "s", "n", argumentos=("importar", BB, MP))
    assert tipos(app).count("transferencia") == 3


def test_pergunta_sobre_lancamentos_suspeitos(app, tmp_path):
    app.executar("s", argumentos=("importar", MP_NOVO))
    outro = tmp_path / "outro.csv"
    texto = Path(MP_NOVO).read_text(encoding="utf-8")
    outro.write_text(texto.replace("MERCADO EXEMPLO", "Mercado"), encoding="utf-8")
    r = app.executar("n", argumentos=("importar", str(outro)))
    assert "podem já estar no banco" in r.stdout
    assert "Nada novo" in r.stdout
    assert len(app.linhas()) == 3


def test_arquivo_com_problema_nao_impede_os_outros(app):
    r = app.executar("s", argumentos=("importar", "nao_existe.csv", BB))
    assert r.returncode == 1
    assert "nao_existe.csv" in r.stderr
    assert "Traceback" not in r.stderr
    assert len(app.linhas()) == 5


def test_formato_desconhecido_indica_o_inspecionar(app, tmp_path):
    arquivo = tmp_path / "x.csv"
    arquivo.write_text("a;b\n1;2\n", encoding="utf-8")
    assert "financas inspecionar" in app.executar(argumentos=("importar", str(arquivo))).stderr


def test_pdf_corrompido_mostra_o_erro(app, tmp_path):
    arquivo = tmp_path / "fatura.pdf"
    arquivo.write_bytes(b"%PDF-1.7 conteudo")
    for comando in ("importar", "inspecionar"):
        r = app.executar(argumentos=(comando, str(arquivo)))
        assert r.returncode == 1
        assert "não foi possível abrir o PDF" in r.stderr
        assert "Traceback" not in r.stderr


def test_importar_fatura(app):
    r = app.executar("s", argumentos=("importar", str(EXEMPLOS / "bb_cartao.pdf")))
    assert r.returncode == 0, r.stderr
    assert "Banco do Brasil (cartão)" in r.stdout
    assert "Entra no balanço de 2026-11" in r.stdout
    assert "confere com o total da fatura" in r.stdout
    assert "Pagamentos da fatura anterior: R$ 100,00" in r.stdout
    assert tipos(app).count("despesa") == 7
    assert tipos(app).count("transferencia") == 1


def test_inspecionar_nao_cria_o_banco(app):
    r = app.executar(argumentos=("inspecionar", BB))
    assert r.returncode == 0, r.stderr
    assert "Tipo Lançamento" in r.stdout
    assert "FULANO" not in r.stdout
    assert not app.banco.exists()


def test_alterar_importado_preserva_a_descricao_do_banco(app):
    app.executar("s", argumentos=("importar", MP_NOVO))
    # mês 2026-07 > despesas > alterar > id 2 > valor > data (sem perguntar a descrição)
    r = app.executar("2026-07", "3", "2", "2", "1.200,00", "", "", "6")
    assert r.returncode == 0, r.stderr
    assert "Programa encerrado." not in r.stdout
    assert ("despesa", "MERCADO EXEMPLO", -120000, "2026-07-03", "2026-07") in app.linhas()
