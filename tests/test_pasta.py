"""Vários arquivos de uma vez: `verificar`, `importar PASTA` e `transferencias`."""

import shutil
from pathlib import Path

import pytest
from faturas import BB, MP, gerar, trocar

from financas.arquivos import Senhas, encontrar_arquivos, sem_dados

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


@pytest.fixture
def pasta(tmp_path):
    pasta = tmp_path / "faturas"
    (pasta / "bb").mkdir(parents=True)
    shutil.copy(EXEMPLOS / "bb_conta.csv", pasta / "bb" / "extrato.CSV")
    shutil.copy(EXEMPLOS / "bb_cartao.pdf", pasta / "bb" / "fatura.pdf")
    shutil.copy(EXEMPLOS / "mp_cartao.pdf", pasta / "mp.pdf")
    (pasta / "outro.xlsx").write_bytes(b"PK")
    return pasta


# --- Encontrar arquivos ---

def test_encontra_csv_e_pdf_nas_subpastas(pasta):
    arquivos, ignorados = encontrar_arquivos([pasta])
    assert [x.name for x in arquivos] == ["extrato.CSV", "fatura.pdf", "mp.pdf"]
    assert [x.name for x in ignorados] == ["outro.xlsx"]


def test_arquivo_indicado_diretamente_nunca_e_ignorado(pasta):
    arquivos, ignorados = encontrar_arquivos([pasta / "outro.xlsx", pasta / "mp.pdf", pasta / "mp.pdf"])
    assert [x.name for x in arquivos] == ["outro.xlsx", "mp.pdf"]
    assert ignorados == []


def test_ignora_arquivos_ocultos(pasta):
    (pasta / ".DS_Store").write_bytes(b"x")
    (pasta / "._mp.pdf").write_bytes(b"x")
    arquivos, ignorados = encontrar_arquivos([pasta])
    assert len(arquivos) == 3
    assert [x.name for x in ignorados] == ["outro.xlsx"]


# --- Senhas ---

def test_a_senha_que_funcionou_e_tentada_nos_proximos(tmp_path):
    from financas.importadores import ler_arquivo

    perguntas = []

    def digitar(mensagem):
        perguntas.append(mensagem)
        return "12345"

    senhas = Senhas(digitar)
    for nome in ("a.pdf", "b.pdf"):
        ler_arquivo(gerar(tmp_path / nome, MP, senha="12345"), senhas.para_arquivo())
    assert len(perguntas) == 1


def test_pergunta_quando_a_senha_guardada_nao_serve(tmp_path):
    from financas.importadores import ler_arquivo

    respostas = iter(["12345", "999"])
    senhas = Senhas(lambda _: next(respostas))
    ler_arquivo(gerar(tmp_path / "a.pdf", MP, senha="12345"), senhas.para_arquivo())
    ler_arquivo(gerar(tmp_path / "b.pdf", BB, senha="999"), senhas.para_arquivo())
    assert list(respostas) == []


# --- Mensagens sem dados ---

@pytest.mark.parametrize(
    ("mensagem", "esperado"),
    [
        ("o arquivo declara -R$ 1.234,56, mas somam R$ 9,00", "o arquivo declara -R$ 9.999,99, mas somam R$ 9,99"),
        ("linha 12: valor inválido: 'FULANO 12'", "linha 12: valor inválido: 'XXXXXX 99'"),
        ("nenhum lançamento encontrado", "nenhum lançamento encontrado"),
    ],
)
def test_sem_dados(mensagem, esperado):
    assert sem_dados(mensagem) == esperado


# --- verificar ---

def test_verificar_resume_sem_gravar_nem_mostrar_dados(app, pasta):
    r = app.executar(argumentos=("verificar", str(pasta)))
    assert r.returncode == 0, r.stderr
    assert "ok        Banco do Brasil (conta)   2026-06  soma confere     5 lançamentos  extrato.CSV" in r.stdout
    assert "ok        Mercado Pago (cartão)     2026-12  soma confere    12 lançamentos  mp.pdf" in r.stdout
    assert "3 ok, 0 recusados" in r.stdout
    assert "1 ignorado por não ser CSV nem PDF: outro.xlsx" in r.stdout
    assert "R$" not in r.stdout
    assert "EXEMPLO" not in r.stdout
    assert not app.banco.exists()


def test_verificar_mostra_o_motivo_da_recusa(app, tmp_path):
    gerar(tmp_path / "ruim.pdf", trocar(BB, "R$ 19,00", "R$ 1,00"))
    r = app.executar(argumentos=("verificar", str(tmp_path / "ruim.pdf")))
    assert r.returncode == 1
    assert "recusado  ruim.pdf: a soma não confere" in r.stdout
    assert "268,96" not in r.stdout


def test_verificar_aponta_mes_faltando(app, pasta):
    setembro = trocar(trocar(MP, "04/12/2026", "04/09/2026"), "29/11/2026", "29/08/2026")
    gerar(pasta / "mp_setembro.pdf", setembro)
    r = app.executar(argumentos=("verificar", str(pasta)))
    assert "Mercado Pago (cartão): 2026-09 a 2026-12, faltam 2026-10, 2026-11" in r.stdout


def test_verificar_aponta_arquivo_repetido(app, pasta):
    shutil.copy(pasta / "mp.pdf", pasta / "mp (1).pdf")
    r = app.executar(argumentos=("verificar", str(pasta)))
    assert "repetido  mp.pdf: igual a mp (1).pdf" in r.stdout


def test_verificar_pasta_vazia(app, tmp_path):
    (tmp_path / "vazia").mkdir()
    r = app.executar(argumentos=("verificar", str(tmp_path / "vazia")))
    assert r.returncode == 1
    assert "Nenhum arquivo CSV ou PDF" in r.stderr


def test_verificar_caminho_que_nao_existe(app, tmp_path):
    r = app.executar(argumentos=("verificar", str(tmp_path / "nada")))
    assert r.returncode == 1
    assert "Traceback" not in r.stderr


# --- importar ---

def test_importar_pasta_com_sim_nao_pergunta_o_que_conferiu(app, pasta):
    r = app.executar("s", argumentos=("importar", "--sim", str(pasta)))
    assert r.returncode == 0, r.stderr
    assert "Importar 5 lançamentos?" not in r.stdout
    assert len(app.linhas()) == 25


def test_sim_ainda_pergunta_quando_nao_ha_saldo_para_conferir(app):
    r = app.executar("n", argumentos=("importar", "--sim", str(EXEMPLOS / "mp_conta_novo.csv")))
    assert "Importar 3 lançamentos?" in r.stdout
    assert app.linhas() == []


def test_pares_sao_perguntados_so_no_fim(app):
    arquivos = [str(EXEMPLOS / nome) for nome in ("bb_conta.csv", "mp_conta_antigo.csv", "mp_cartao.pdf")]
    r = app.executar("n", argumentos=("importar", "--sim", *arquivos))
    assert r.returncode == 0, r.stderr
    assert r.stdout.index("mesmo dinheiro") > r.stdout.index("mp_cartao.pdf")
    assert r.stdout.count("categorizados automaticamente") == 1


def test_comando_transferencias_retoma_os_pares(app):
    """Se a importação for interrompida, os pares continuam podendo ser confirmados."""
    arquivos = [str(EXEMPLOS / nome) for nome in ("bb_conta.csv", "mp_conta_antigo.csv")]
    app.executar("n", argumentos=("importar", "--sim", *arquivos))
    antes = [linha[0] for linha in app.linhas()].count("transferencia")
    r = app.executar("s", argumentos=("transferencias",))
    assert r.returncode == 0, r.stderr
    assert [linha[0] for linha in app.linhas()].count("transferencia") == antes + 2
    assert "Nenhuma transferência pendente" in app.executar(argumentos=("transferencias",)).stdout
