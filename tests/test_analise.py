"""Cálculos da análise exploratória. Valores sempre em centavos."""

import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from financas import analise, banco, demonstracao
from financas.regras import Transacao, resumir

RAIZ = Path(__file__).resolve().parent.parent


def t(centavos, data=(2026, 6, 5), mes=None, tipo=None, descricao="LOJA", conta="bb_conta", **outros):
    data = date(*data)
    tipo = tipo or ("receita" if centavos > 0 else "despesa")
    return Transacao(conta, data, mes or f"{data:%Y-%m}", descricao, centavos, tipo, **outros)


@pytest.fixture
def carregar(tmp_path):
    def carregar(*transacoes):
        conexao = banco.abrir(tmp_path / "financas.db")
        try:
            for transacao in transacoes:
                banco.inserir(conexao, transacao)
            return analise.carregar(conexao)
        finally:
            conexao.close()
    return carregar


def por_mes(serie):
    return {str(mes): int(valor) for mes, valor in serie.items()}


def test_evolucao_mensal_inclui_meses_sem_movimento(carregar):
    """Um mês vazio precisa aparecer: some do gráfico quem não está na tabela."""
    df = carregar(t(5000), t(-2000), t(-1000, (2026, 8, 1)))
    tabela = analise.evolucao_mensal(df)
    assert por_mes(tabela["receitas"]) == {"2026-06": 5000, "2026-07": 0, "2026-08": 0}
    assert por_mes(tabela["despesas"]) == {"2026-06": 2000, "2026-07": 0, "2026-08": 1000}
    assert por_mes(tabela["saldo"]) == {"2026-06": 3000, "2026-07": 0, "2026-08": -1000}


def test_evolucao_ignora_transferencias_e_desconta_estornos(carregar):
    df = carregar(t(-9000, tipo="transferencia"), t(-2000), t(500, tipo="despesa"))
    assert por_mes(analise.evolucao_mensal(df)["despesas"]) == {"2026-06": 1500}


def test_cartao_entra_no_mes_da_fatura(carregar):
    df = carregar(t(-2000, (2026, 5, 20), mes="2026-06", conta="bb_cartao"))
    assert por_mes(analise.evolucao_mensal(df)["despesas"]) == {"2026-06": 2000}


def test_gasto_por_categoria(carregar):
    df = carregar(
        t(-2000, categoria="mercado"), t(-3000, (2026, 7, 1), categoria="mercado"), t(-9000, categoria="moradia"), t(-1)
    )
    tabela = analise.gasto_por_categoria(df)
    assert list(tabela.columns) == ["moradia", "mercado", "sem categoria"]  # da maior para a menor
    assert por_mes(tabela["mercado"]) == {"2026-06": 2000, "2026-07": 3000}


def test_maiores_estabelecimentos(carregar):
    df = carregar(
        t(-1000, descricao="PADARIA 01"), t(-1500, descricao="PADARIA 02"), t(-2000, descricao="LOJA"), t(-1, descricao="X")
    )
    tabela = analise.maiores_estabelecimentos(df, quantidade=2)
    assert tabela.to_dict("index") == {
        "padaria": {"total": 2500, "compras": 2}, "loja": {"total": 2000, "compras": 1},
    }


def test_estorno_desconta_do_total_mas_nao_e_compra(carregar):
    df = carregar(t(-3000), t(1000, tipo="despesa", descricao="Estorno LOJA"))
    assert analise.maiores_estabelecimentos(df).to_dict("index") == {"loja": {"total": 2000, "compras": 1}}


def test_cobertura_mostra_mes_sem_arquivo(carregar):
    df = carregar(t(-1), t(-1, (2026, 8, 1)), t(-1, (2026, 7, 1), conta="mp_cartao"))
    assert analise.cobertura(df).loc["bb_conta"].tolist() == [1, 0, 1]


def test_dia_da_semana_e_media_por_dia_e_nao_total(carregar):
    # segundas 1, 8 e 15/06 com R$ 30 no total; terça 2/06 com R$ 10
    df = carregar(t(-2000, (2026, 6, 1)), t(-1000, (2026, 6, 15)), t(-1000, (2026, 6, 2)))
    serie = analise.gasto_por_dia_da_semana(df)
    assert serie.index[0] == "seg"
    assert (serie["seg"], serie["ter"], serie["qua"]) == (1000, 500, 0)


def test_dia_da_semana_ignora_parcelas_e_encargos(carregar):
    df = carregar(
        t(-1000, (2026, 6, 1)), t(-5000, (2026, 6, 1), parcela=2, total_parcelas=3), t(-700, (2026, 6, 1), categoria="encargos")
    )
    assert analise.gasto_por_dia_da_semana(df)["seg"] == 1000


def parcela(n, total, mes, centavos=-1000, **outros):
    return t(centavos, (2026, 5, 20), mes, conta="mp_cartao", parcela=n, total_parcelas=total, **outros)


def test_parcelas_futuras(carregar):
    df = carregar(parcela(1, 4, "2026-06"), parcela(2, 4, "2026-07"), parcela(2, 3, "2026-07", -500, descricao="OUTRA"))
    assert por_mes(analise.parcelas_futuras(df)) == {"2026-08": 1500, "2026-09": 1000}


def test_parcelas_futuras_de_duas_compras_iguais(carregar):
    df = carregar(parcela(1, 2, "2026-06"), parcela(1, 2, "2026-06"))
    assert por_mes(analise.parcelas_futuras(df)) == {"2026-07": 2000}


def test_parcelas_futuras_nao_inclui_o_que_ja_venceu(carregar):
    """Faltou importar julho: a parcela 2 já passou e só a 3 é futura."""
    df = carregar(parcela(1, 3, "2026-06"), t(-1, (2026, 7, 1), "2026-07", conta="mp_cartao"))
    assert por_mes(analise.parcelas_futuras(df)) == {"2026-08": 1000}


def test_sem_parcelas_futuras(carregar):
    assert analise.parcelas_futuras(carregar(parcela(3, 3, "2026-06"))).empty


def test_banco_vazio_explica_o_que_fazer(carregar):
    with pytest.raises(ValueError, match="importar"):
        carregar()


# --- Dados de demonstração ---

@pytest.fixture(scope="module")
def demonstracao_pronta(tmp_path_factory):
    conexao = banco.abrir(tmp_path_factory.mktemp("demo") / "financas.db")
    demonstracao.gerar(conexao)
    yield conexao
    conexao.close()


def test_analise_bate_com_o_balanco_do_app(demonstracao_pronta):
    """Dois caminhos de cálculo, um em Pandas e outro sem: precisam concordar."""
    tabela = analise.evolucao_mensal(analise.carregar(demonstracao_pronta))
    assert len(tabela) >= 12
    for mes, linha in tabela.iterrows():
        resumo = resumir(banco.listar(demonstracao_pronta, str(mes)))
        assert (linha["receitas"], linha["despesas"]) == (resumo.receitas, resumo.despesas)


def test_demonstracao_e_sempre_igual(demonstracao_pronta, tmp_path):
    outra = banco.abrir(tmp_path / "outra.db")
    demonstracao.gerar(outra)
    pd.testing.assert_frame_equal(analise.carregar(outra), analise.carregar(demonstracao_pronta))
    outra.close()


def test_notebook_roda_do_inicio_ao_fim(tmp_path):
    r = subprocess.run(
        [sys.executable, str(RAIZ / "notebooks" / "analise.py")],
        env={**os.environ, "MPLBACKEND": "Agg", "PYTHONUTF8": "1", "FINANCAS_PASTA": str(tmp_path)},
        capture_output=True, encoding="utf-8", timeout=120,
    )
    assert r.returncode == 0, r.stderr
    assert not (tmp_path / "financas.db").exists()  # a demonstração não toca nos dados reais
