"""Do arquivo ao banco: tipos, duplicatas e transferências entre contas."""

import shutil
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from financas import banco
from financas.importacao import ArquivoJaImportado, gravar, preparar
from financas.regras import Transacao, definir_tipo, encontrar_pares

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


@pytest.fixture
def conexao(tmp_path):
    conexao = banco.abrir(tmp_path / "financas.db")
    yield conexao
    conexao.close()


def importar(conexao, caminho, **opcoes):
    return gravar(conexao, preparar(conexao, caminho), **opcoes)


def recorte(tmp_path, nome, linhas):
    """Novo arquivo do MP (layout novo) só com as linhas indicadas."""
    todas = (EXEMPLOS / "mp_conta_novo.csv").read_text(encoding="utf-8").splitlines()
    caminho = tmp_path / nome
    caminho.write_text("\n".join([todas[0], *(todas[i] for i in linhas)]) + "\n", encoding="utf-8")
    return caminho


# --- Tipos ---

@pytest.mark.parametrize(
    ("descricao", "centavos", "tipo"),
    [
        ("Recebimento de Proventos", 250000, "receita"),
        ("Compra com Cartão - MERCADO", -5000, "despesa"),
        ("Pagto cartão crédito", -45000, "transferencia"),
        ("Pagamento de fatura Cartão de crédito", -30000, "transferencia"),
        ("PAGAMENTO DA FATURA", -30000, "transferencia"),
        ("Pix recebido - pagamento de fatura CLIENTE", 30000, "receita"),
        ("BB Rende Fácil - Rende Facil", -50000, "transferencia"),
        ("BB Rende Fácil - Rende Facil", 50000, "transferencia"),
        ("Pagamento com cartão de débito PADARIA", -1000, "despesa"),
        ("Pagamento de conta - ENERGIA", -20000, "despesa"),
        ("Rendimentos", 12, "receita"),
    ],
)
def test_define_o_tipo(descricao, centavos, tipo):
    assert definir_tipo("bb_conta", descricao, centavos) == tipo


# --- Duplicatas ---

def test_importa_e_mantem_gastos_identicos_no_mesmo_dia(conexao):
    assert len(importar(conexao, EXEMPLOS / "mp_conta_antigo.csv")) == 5
    padaria = [t for t in banco.listar(conexao, "2026-06") if "PADARIA" in t.descricao]
    assert len(padaria) == 2


def test_o_mesmo_arquivo_com_outro_nome_e_recusado(conexao, tmp_path):
    importar(conexao, EXEMPLOS / "bb_conta.csv")
    copia = shutil.copy(EXEMPLOS / "bb_conta.csv", tmp_path / "copia.csv")
    with pytest.raises(ArquivoJaImportado):
        preparar(conexao, Path(copia))


def test_periodos_sobrepostos_so_acrescentam_o_que_falta(conexao, tmp_path):
    importar(conexao, recorte(tmp_path, "a.csv", [1, 2]))
    preparo = preparar(conexao, recorte(tmp_path, "b.csv", [2, 3]))
    assert (len(preparo.novas), len(preparo.repetidas), len(preparo.suspeitas)) == (1, 1, 0)
    gravar(conexao, preparo)
    assert len(banco.listar(conexao, "2026-07")) == 3


def test_mesmo_valor_e_dia_com_outra_descricao_e_suspeito(conexao, tmp_path):
    importar(conexao, recorte(tmp_path, "a.csv", [1, 2]))
    outro = recorte(tmp_path, "b.csv", [2])
    outro.write_text(outro.read_text(encoding="utf-8").replace("MERCADO EXEMPLO", "Mercado Ex."), encoding="utf-8")
    preparo = preparar(conexao, outro)
    assert (len(preparo.novas), len(preparo.suspeitas)) == (0, 1)
    assert gravar(conexao, preparo) == []
    assert len(banco.listar(conexao, "2026-07")) == 2


def test_suspeitas_entram_se_a_pessoa_confirmar(conexao, tmp_path):
    importar(conexao, recorte(tmp_path, "a.csv", [2]))
    outro = recorte(tmp_path, "b.csv", [2])
    outro.write_text(outro.read_text(encoding="utf-8").replace("MERCADO EXEMPLO", "Outro"), encoding="utf-8")
    assert len(importar(conexao, outro, incluir_suspeitas=True)) == 1


def arquivo_mp(tmp_path, nome, *linhas):
    """Arquivo do MP com linhas (descrição, valor), todas em 03/07/2026."""
    cabecalho = "SETTLEMENT_DATE;TRANSACTION_TYPE;SOURCE_ID;DESCRIPTION;REAL_AMOUNT"
    corpo = [f"2026-07-03T10:00:00.000-04:00;SETTLEMENT;1;{descricao};{valor}" for descricao, valor in linhas]
    caminho = tmp_path / nome
    caminho.write_text("\n".join([cabecalho, *corpo]) + "\n", encoding="utf-8")
    return caminho


def test_gasto_novo_de_mesmo_valor_nao_e_suspeito_se_o_antigo_foi_reconhecido(conexao, tmp_path):
    importar(conexao, arquivo_mp(tmp_path, "a.csv", ("Padaria", "-10.00")))
    preparo = preparar(conexao, arquivo_mp(tmp_path, "b.csv", ("Padaria", "-10.00"), ("Farmácia", "-10.00")))
    assert [t.descricao for t in preparo.repetidas] == ["Padaria"]
    assert [t.descricao for t in preparo.novas] == ["Farmácia"]


def test_cada_lancamento_gravado_explica_no_maximo_um_suspeito(conexao, tmp_path):
    importar(conexao, arquivo_mp(tmp_path, "a.csv", ("Padaria", "-10.00")))
    preparo = preparar(conexao, arquivo_mp(tmp_path, "b.csv", ("Pad.", "-10.00"), ("Farmácia", "-10.00")))
    assert (len(preparo.novas), len(preparo.suspeitas)) == (1, 1)


def test_erro_no_meio_nao_grava_nada(conexao):
    preparo = preparar(conexao, EXEMPLOS / "bb_conta.csv")
    preparo.novas.append(preparo.novas[0])  # chave repetida: o banco recusa a última linha
    with pytest.raises(sqlite3.IntegrityError):
        gravar(conexao, preparo)
    assert banco.listar(conexao, "2026-06") == []
    preparar(conexao, EXEMPLOS / "bb_conta.csv")  # e o arquivo não ficou marcado como importado


# --- Transferências entre contas próprias ---

def test_encontra_o_pix_do_bb_para_o_mercado_pago(conexao):
    importar(conexao, EXEMPLOS / "bb_conta.csv")
    novas = importar(conexao, EXEMPLOS / "mp_conta_antigo.csv")
    pares = encontrar_pares(novas, banco.listar(conexao, "2026-06"))
    assert [(a.conta, b.conta, a.valor_centavos) for a, b in pares] == [("mp_conta", "bb_conta", 120000)]


def movimento(id_, conta, dia, centavos):
    tipo = "receita" if centavos > 0 else "despesa"
    return Transacao(conta, date(2026, 6, dia), "2026-06", "Pix", centavos, tipo, id=id_)


def test_par_aceita_um_dia_de_diferenca_e_nao_dois():
    saida = movimento(1, "bb_conta", 5, -1000)
    assert len(encontrar_pares([saida], [saida, movimento(2, "mp_conta", 6, 1000)])) == 1
    assert encontrar_pares([saida], [saida, movimento(2, "mp_conta", 7, 1000)]) == []


def test_nao_forma_par_na_mesma_conta():
    compra, estorno = movimento(1, "mp_conta", 5, -1000), movimento(2, "mp_conta", 5, 1000)
    assert encontrar_pares([compra, estorno], [compra, estorno]) == []


def test_cada_movimento_entra_em_um_par_so():
    entradas = [movimento(1, "mp_conta", 5, 1000), movimento(2, "mp_conta", 5, 1000)]
    saida = movimento(3, "bb_conta", 5, -1000)
    assert len(encontrar_pares(entradas, [*entradas, saida])) == 1
