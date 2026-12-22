"""Faturas de cartão em PDF: leitura, datas, parcelas e importação."""

from datetime import date

import pytest
from faturas import BB, EXEMPLOS, MP, MP_BOLETO, gerar, trocar

from financas import banco
from financas.importacao import gravar, preparar
from financas.importadores import ErroDeLeitura, ler_arquivo
from financas.importadores.base import deduzir_data
from financas.inspecao import inspecionar
from financas.regras import encontrar_pares, resumir


def resumo(extrato):
    return [(x.data, x.descricao, x.valor_centavos, x.parcela, x.total_parcelas) for x in extrato.lancamentos]


@pytest.fixture
def conexao(tmp_path):
    conexao = banco.abrir(tmp_path / "financas.db")
    yield conexao
    conexao.close()


# --- Leitura ---

def test_fatura_do_banco_do_brasil():
    extrato = ler_arquivo(EXEMPLOS / "bb_cartao.pdf")
    assert (extrato.conta, extrato.mes_referencia, extrato.conferido) == ("bb_cartao", "2026-11", True)
    assert resumo(extrato) == [
        (date(2026, 10, 16), "LANCHE EXEMPLO FLORIANOPOLIS", -1900, None, None),
        (date(2026, 11, 11), "ANUIDADE DIFERENCIADA", -1800, 8, 12),  # data da cobrança, não da contratação
        (date(2026, 8, 20), "LOJA EXEMPLO FLORIANOPOL", -9998, 3, 3),
        (date(2025, 12, 15), "MOVEIS EXEMPLO SAO JOSE", -10998, 11, 12),
        (date(2026, 11, 3), "LOJA EXEMPLO ESTORNO", 1000, None, None),
    ]


def test_fatura_do_mercado_pago():
    extrato = ler_arquivo(EXEMPLOS / "mp_cartao.pdf")
    assert (extrato.conta, extrato.mes_referencia, extrato.conferido) == ("mp_cartao", "2026-12", True)
    assert resumo(extrato) == [
        (date(2026, 11, 2), "LOJA*EXEMPLO", -4000, None, None),
        (date(2025, 10, 9), "CELULAR EXEMPLO", -3000, 14, 18),
        (date(2026, 11, 27), "CURSO EXEMPLO", -3000, 1, 12),
        (date(2026, 11, 28), "Estorno LOJA*EXEMPLO", 500, None, None),
    ]


@pytest.mark.parametrize(("paginas", "valor"), [(BB, "R$ 19,00"), (MP, "R$ 40,00")])
def test_recusa_fatura_que_nao_fecha(tmp_path, paginas, valor):
    caminho = gerar(tmp_path / "x.pdf", trocar(paginas, valor, "R$ 1,00"))
    with pytest.raises(ErroDeLeitura, match="não confere"):
        ler_arquivo(caminho)


@pytest.mark.parametrize(("paginas", "antes"), [(BB, "Total da Fatura"), (MP, "Total")])
def test_recusa_fatura_sem_total(tmp_path, paginas, antes):
    """Sem o total não há como saber se alguma compra ficou de fora."""
    caminho = gerar(tmp_path / "x.pdf", trocar(paginas, antes, "Xxxxx"))
    with pytest.raises(ErroDeLeitura, match="total"):
        ler_arquivo(caminho)


def test_bb_com_saldo_anterior_nao_pago_por_inteiro(tmp_path):
    paginas = trocar(trocar(BB, "R$ -100,00", "R$ -60,00"), "R$ 236,96", "R$ 276,96")
    extrato = ler_arquivo(gerar(tmp_path / "x.pdf", paginas))
    assert extrato.conferido
    assert extrato.total_lido == -23696


def test_boleto_do_mercado_pago_explica_o_que_fazer(tmp_path):
    with pytest.raises(ErroDeLeitura, match="fatura detalhada"):
        ler_arquivo(gerar(tmp_path / "x.pdf", MP_BOLETO))


def test_pdf_sem_texto(tmp_path):
    with pytest.raises(ErroDeLeitura, match="imagem"):
        ler_arquivo(gerar(tmp_path / "x.pdf", [[]]))


def test_pdf_corrompido(tmp_path):
    caminho = tmp_path / "x.pdf"
    caminho.write_bytes(b"%PDF-1.7 conteudo")
    with pytest.raises(ErroDeLeitura):
        ler_arquivo(caminho)


# --- Datas sem ano ---

@pytest.mark.parametrize(
    ("dia", "mes", "parcela", "esperada"),
    [
        (5, 1, 1, date(2027, 1, 5)),
        (28, 12, 1, date(2026, 12, 28)),  # compra de dezembro na fatura de janeiro
        (12, 1, 1, date(2027, 1, 12)),  # lançada logo após o fechamento
        (28, 12, 13, date(2025, 12, 28)),
        (29, 2, 1, date(2024, 2, 29)),
    ],
)
def test_deduz_o_ano(dia, mes, parcela, esperada):
    assert deduzir_data(dia, mes, fechamento=date(2027, 1, 10), parcela=parcela) == esperada


# --- Senha ---

def test_pede_a_senha_ate_acertar(tmp_path):
    caminho = gerar(tmp_path / "x.pdf", MP, senha="12345")
    respostas = iter(["errada", "12345"])
    assert len(ler_arquivo(caminho, pedir_senha=lambda _: next(respostas)).lancamentos) == 4


def test_senha_em_branco_desiste(tmp_path):
    caminho = gerar(tmp_path / "x.pdf", MP, senha="12345")
    with pytest.raises(ErroDeLeitura, match="senha"):
        ler_arquivo(caminho, pedir_senha=lambda _: "")


def test_sem_ter_como_perguntar_a_senha(tmp_path):
    with pytest.raises(ErroDeLeitura, match="senha"):
        ler_arquivo(gerar(tmp_path / "x.pdf", MP, senha="12345"))


# --- Importação ---

def test_cartao_so_gera_despesas_no_mes_do_vencimento(conexao):
    gravadas = gravar(conexao, preparar(conexao, EXEMPLOS / "bb_cartao.pdf"))
    assert {t.tipo for t in gravadas} == {"despesa"}
    assert len(banco.listar(conexao, "2026-11")) == 5
    assert resumir(gravadas).despesas == 23696  # o estorno já está descontado


def test_parcela_seguinte_nao_e_repetida_nem_suspeita(conexao, tmp_path):
    gravar(conexao, preparar(conexao, EXEMPLOS / "mp_cartao.pdf"))
    seguinte = trocar(MP, "Parcela 14 de 18", "Parcela 15 de 18")
    for antes, depois in (("29/11/2026", "29/12/2026"), ("04/12/2026", "04/01/2027")):
        seguinte = trocar(seguinte, antes, depois)
    preparo = preparar(conexao, gerar(tmp_path / "x.pdf", seguinte))
    assert [(t.descricao, t.parcela, t.mes_referencia) for t in preparo.novas if t.total_parcelas == 18] == [
        ("CELULAR EXEMPLO", 15, "2027-01")
    ]


def test_mesma_fatura_em_outro_pdf_nao_duplica(conexao, tmp_path):
    gravar(conexao, preparar(conexao, EXEMPLOS / "mp_cartao.pdf"))
    preparo = preparar(conexao, gerar(tmp_path / "x.pdf", [*MP, [[(40, "página extra")]]]))
    assert (len(preparo.novas), len(preparo.repetidas), len(preparo.suspeitas)) == (0, 4, 0)


def test_compra_no_cartao_nao_forma_par_com_a_conta(conexao, tmp_path):
    """Receber R$ 40 no dia em que gastou R$ 40 no cartão é coincidência."""
    gravar(conexao, preparar(conexao, EXEMPLOS / "mp_cartao.pdf"))
    csv = tmp_path / "x.csv"
    csv.write_text(
        "SETTLEMENT_DATE;TRANSACTION_TYPE;DESCRIPTION;REAL_AMOUNT\n2026-11-02T10:00:00-03:00;S;Pix;40.00\n",
        encoding="utf-8",
    )
    novas = gravar(conexao, preparar(conexao, csv))
    todas = banco.listar_importadas(conexao, None, date(2026, 11, 1), date(2026, 11, 30))
    assert encontrar_pares(novas, todas) == []


# --- Inspeção ---

@pytest.mark.parametrize("nome", ["bb_cartao.pdf", "mp_cartao.pdf"])
def test_inspecionar_fatura_nao_revela_dados(nome):
    conteudo = inspecionar(EXEMPLOS / nome).split("Conteúdo")[1]
    for segredo in ("EXEMPLO", "LANCHE", "CELULAR", "FLORIANOPOLIS", "2026", "19,00", "4700"):
        assert segredo not in conteudo


def test_inspecionar_fatura_mostra_os_titulos():
    bb = inspecionar(EXEMPLOS / "bb_cartao.pdf")
    assert "Fatura fechada em 99/99/9999" in bb
    assert "99/99 XXXX XXXXXXX PARC 99/99 XXXXXXXXXXX BR R$ 99,99" in bb
    mp = inspecionar(EXEMPLOS / "mp_cartao.pdf")
    assert "Movimentações na fatura" in mp
    assert "99/99 XXXXXXX XXXXXXX Parcela 99 de 99 R$ 99,99" in mp


def test_inspecionar_pdf_mantem_a_ordem_e_as_repeticoes(tmp_path):
    """A ordem das seções importa: um mesmo formato pode aparecer em várias."""
    linhas = [
        [(40, "Movimentações na fatura")],
        [(40, "02/11 LOJA UM R$ 40,00")],
        [(40, "03/11 LOJA SEIS R$ 41,00")],
        [(40, "03/11 LOJA DEZ R$ 42,00")],
        [(40, "Total R$ 99,00")],
        [(40, "Cartão Visa [************1234]")],
        [(40, "Total R$ 98,00")],
    ]
    saida = inspecionar(gerar(tmp_path / "x.pdf", [linhas])).split(":\n", 3)[-1]
    assert saida.splitlines() == [
        "Movimentações na fatura",
        "99/99 XXXX XX R$ 99,99",
        "99/99 XXXX XXXX R$ 99,99",
        "99/99 XXXX XXX R$ 99,99",
        "Total R$ 99,99",
        "Cartão Visa [************9999]",
        "Total R$ 99,99",
    ]


def test_inspecionar_pdf_resume_textos_corridos_e_repeticoes_seguidas(tmp_path):
    linhas = [[(40, t)] for t in (
        "O valor total pode mudar", "conforme o contrato",
        "02/11 LOJA UM R$ 40,00", "03/11 LOJA UM R$ 41,00",
    )]
    saida = inspecionar(gerar(tmp_path / "x.pdf", [linhas]))
    assert "(2 linhas de texto corrido)" in saida
    assert "99/99 XXXX XX R$ 99,99  (2 vezes)" in saida


def test_inspecionar_pdf_nao_corta_faturas_longas(tmp_path):
    linhas = [[(40, f"02/11 {'A' * n} R$ 40,00")] for n in range(1, 81)]
    saida = inspecionar(gerar(tmp_path / "x.pdf", [linhas[:40], linhas[40:], [[(40, "Lançamentos futuros")]]]))
    assert "Lançamentos futuros" in saida


@pytest.mark.parametrize("titulo", ["IOF do rotativo", "Juros de mora", "Multa por atraso", "Saldo inicial"])
def test_inspecionar_mostra_encargos_e_saldos(tmp_path, titulo):
    assert titulo in inspecionar(gerar(tmp_path / "x.pdf", [[[(40, f"02/11 {titulo} R$ 1,00")]]]))


def test_inspecionar_pdf_com_senha(tmp_path):
    caminho = gerar(tmp_path / "x.pdf", MP, senha="12345")
    assert "Movimentações na fatura" in inspecionar(caminho, pedir_senha=lambda _: "12345")
