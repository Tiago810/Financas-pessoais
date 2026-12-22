"""Faturas de cartão em PDF: leitura, datas, parcelas e importação."""

from datetime import date

import pytest
from faturas import BB, EXEMPLOS, MP, MP_BOLETO, gerar, trocar

from financas import banco
from financas.importacao import gravar, preparar
from financas.importadores import ErroDeLeitura, ler_arquivo
from financas.importadores.base import deduzir_data
from financas.inspecao import inspecionar
from financas.regras import Transacao, encontrar_pares, resumir


def resumo(extrato):
    return [
        (x.data, x.descricao, x.valor_centavos, x.parcela, x.total_parcelas)
        for x in extrato.lancamentos if not x.pagamento
    ]


def pagamentos(extrato):
    return [(x.data, x.descricao, x.valor_centavos) for x in extrato.lancamentos if x.pagamento]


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
        (date(2026, 11, 11), "DESC DIFERENC ANUI.", 1800, 8, 12),  # anuidade: data da cobrança
        (date(2026, 10, 16), "LANCHE EXEMPLO FLORIANOPOLIS", -1900, None, None),
        (date(2026, 10, 20), "PIX - FULANO DE TAL", -5000, None, None),
        (date(2026, 11, 11), "ANUIDADE DIFERENCIADA", -1800, 8, 12),  # data da cobrança, não da contratação
        (date(2026, 8, 20), "LOJA EXEMPLO FLORIANOPOL", -9998, 3, 3),
        (date(2025, 12, 15), "MOVEIS EXEMPLO SAO JOSE", -10998, 11, 12),
        (date(2026, 11, 3), "LOJA EXEMPLO ESTORNO", 1000, None, None),
    ]
    assert pagamentos(extrato) == [(date(2026, 10, 26), "PGTO. QR CODE PIX 4700", 10000)]


def test_fatura_do_mercado_pago():
    extrato = ler_arquivo(EXEMPLOS / "mp_cartao.pdf")
    assert (extrato.conta, extrato.mes_referencia, extrato.conferido) == ("mp_cartao", "2026-12", True)
    assert resumo(extrato) == [
        (date(2026, 11, 3), "Ajuste de valor cobrado", 100, None, None),  # crédito, segundo o resumo
        (date(2026, 11, 3), "Ajuste de valor cobrado", 100, None, None),
        (date(2026, 11, 4), "IOF do rotativo", -100, None, None),
        (date(2026, 11, 4), "Juros de mora", -200, None, None),
        (date(2026, 11, 4), "Multa por atraso", -200, None, None),
        (date(2026, 11, 4), "Juros do rotativo", -1250, None, None),
        (date(2026, 11, 2), "LOJA*EXEMPLO", -4000, None, None),
        (date(2025, 10, 9), "CELULAR EXEMPLO", -3000, 14, 18),
        (date(2026, 11, 28), "Estorno LOJA*EXEMPLO", 500, None, None),
        (date(2026, 11, 27), "CURSO EXEMPLO", -3000, 1, 12),
        (date(2026, 11, 27), "SERVICO EXEMPLO", -3500, None, None),
    ]
    assert pagamentos(extrato) == [(date(2026, 11, 3), "Pagamento da fatura de novembro/2026", 5000)]


def test_mp_descobre_pelo_resumo_se_o_ajuste_e_cobranca(tmp_path):
    """O texto não diz se o ajuste soma ou desconta. Os totais do resumo dizem."""
    paginas = trocar(trocar(MP, "R$ 3,00", "R$ 5,00"), "R$ 52,00", "R$ 50,00")
    extrato = ler_arquivo(gerar(tmp_path / "x.pdf", paginas))
    assert [v for _, d, v, *_ in resumo(extrato) if d.startswith("Ajuste")] == [-100, -100]


@pytest.mark.parametrize(
    ("antes", "depois", "erro"),
    [
        ("R$ 65,00", "R$ 66,00", "uma das seções"),
        ("R$ 130,00", "R$ 131,00", "consumos"),
        ("R$ 12,50", "R$ 13,50", "uma das seções|encargos"),
        ("R$ 52,00", "R$ 53,00", "encargos"),
    ],
)
def test_mp_diz_qual_conferencia_falhou(tmp_path, antes, depois, erro):
    paginas = trocar(MP, antes, depois) if antes != "R$ 12,50" else [trocar(MP[:1], antes, depois)[0], *MP[1:]]
    with pytest.raises(ErroDeLeitura, match=erro):
        ler_arquivo(gerar(tmp_path / "x.pdf", paginas))


@pytest.mark.parametrize(("paginas", "valor"), [(BB, "R$ 19,00"), (MP, "R$ 40,00")])
def test_recusa_fatura_que_nao_fecha(tmp_path, paginas, valor):
    caminho = gerar(tmp_path / "x.pdf", trocar(paginas, valor, "R$ 1,00"))
    with pytest.raises(ErroDeLeitura, match="não confere"):
        ler_arquivo(caminho)


@pytest.mark.parametrize(("paginas", "antes"), [(BB, "Total da Fatura"), (MP, "Consumos de")])
def test_recusa_fatura_sem_total(tmp_path, paginas, antes):
    """Sem o total não há como saber se alguma compra ficou de fora."""
    caminho = gerar(tmp_path / "x.pdf", trocar(paginas, antes, "Xxxxx"))
    with pytest.raises(ErroDeLeitura, match="total|totais"):
        ler_arquivo(caminho)


def test_bb_com_saldo_anterior_nao_pago_por_inteiro(tmp_path):
    paginas = trocar(trocar(BB, "R$ -100,00", "R$ -60,00"), "R$ 268,96", "R$ 308,96")
    extrato = ler_arquivo(gerar(tmp_path / "x.pdf", paginas))
    assert extrato.conferido
    assert extrato.total_lido == -26896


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


def test_mp_fatura_so_com_encargos(tmp_path):
    capa = trocar(MP[:1], "R$ 130,00", "R$ 0,00")
    extrato = ler_arquivo(gerar(tmp_path / "x.pdf", [*capa, MP[1][:10], MP[3]]))
    assert len(resumo(extrato)) == 6


def test_mp_secao_de_compras_sem_total(tmp_path):
    sem_total = [MP[0], MP[1], MP[2][:-1], MP[3]]
    with pytest.raises(ErroDeLeitura, match="terminou sem o total"):
        ler_arquivo(gerar(tmp_path / "x.pdf", sem_total))


def test_linhas_de_valor_zero_sao_ignoradas(tmp_path):
    bb = trocar(trocar(BB, "R$ 18,00", "R$ 0,00"), "R$ -18,00", "R$ 0,00")
    assert len(resumo(ler_arquivo(gerar(tmp_path / "bb.pdf", bb)))) == 5
    mp = trocar(trocar(MP, "R$ 35,00", "R$ 0,00"), "R$ 130,00", "R$ 95,00")
    assert len(resumo(ler_arquivo(gerar(tmp_path / "mp.pdf", mp)))) == 10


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
    assert len(ler_arquivo(caminho, pedir_senha=lambda _: next(respostas)).lancamentos) == 12


def test_senha_em_branco_desiste(tmp_path):
    caminho = gerar(tmp_path / "x.pdf", MP, senha="12345")
    with pytest.raises(ErroDeLeitura, match="senha"):
        ler_arquivo(caminho, pedir_senha=lambda _: "")


def test_sem_ter_como_perguntar_a_senha(tmp_path):
    with pytest.raises(ErroDeLeitura, match="senha"):
        ler_arquivo(gerar(tmp_path / "x.pdf", MP, senha="12345"))


# --- Importação ---

def test_cartao_gera_despesas_no_mes_do_vencimento(conexao):
    gravadas = gravar(conexao, preparar(conexao, EXEMPLOS / "bb_cartao.pdf"))
    assert [t.descricao for t in gravadas if t.tipo != "despesa"] == ["PGTO. QR CODE PIX 4700"]
    assert len(banco.listar(conexao, "2026-11", "despesa")) == 7
    assert resumir(gravadas).despesas == 26896  # o estorno já está descontado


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
    assert (len(preparo.novas), len(preparo.repetidas), len(preparo.suspeitas)) == (0, 12, 0)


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


def extrato_bb(tmp_path, *linhas):
    """Extrato da conta do BB com linhas (data, lançamento, detalhes, valor, tipo)."""
    corpo = [f'"{d}","{lanc}","{det}","{n}","{v}","{t}"' for n, (d, lanc, det, v, t) in enumerate(linhas)]
    caminho = tmp_path / "bb.csv"
    cabecalho = '"Data","Lançamento","Detalhes","N° documento","Valor","Tipo Lançamento"'
    caminho.write_text("\n".join([cabecalho, *corpo]) + "\n", encoding="cp1252")
    return caminho


PIX_NO_CREDITO = [
    ("20/10/2026", "Recebimento Pix Cartão", "FULANO DE TAL", "50,00", "Entrada"),
    ("20/10/2026", "Pix - Enviado", "FULANO DE TAL", "-50,00", "Saída"),
]


@pytest.mark.parametrize("fatura_primeiro", [True, False])
def test_pix_no_credito_nao_conta_duas_vezes(conexao, tmp_path, fatura_primeiro):
    """O cartão deposita na conta e a conta envia o Pix: o gasto é um só."""
    arquivos = [EXEMPLOS / "bb_cartao.pdf", extrato_bb(tmp_path, *PIX_NO_CREDITO)]
    if not fatura_primeiro:
        arquivos.reverse()
    gravar(conexao, preparar(conexao, arquivos[0]))
    novas = gravar(conexao, preparar(conexao, arquivos[1]))
    todas = banco.listar_importadas(conexao, None, date(2026, 10, 1), date(2026, 11, 30))
    pares = [{(t.conta, t.valor_centavos) for t in par} for par in encontrar_pares(novas, todas)]
    assert pares == [{("bb_cartao", -5000), ("bb_conta", 5000)}]


def movimento(id_, conta, centavos, descricao, tipo):
    return Transacao(conta, date(2026, 11, 3), "2026-11", descricao, centavos, tipo, id=id_)


def test_pix_no_credito_prefere_a_conta_corrente():
    """Pix no crédito para pagar outro cartão: o dinheiro passou pela conta."""
    pix = movimento(1, "bb_cartao", -5000, "PIX - MERCADO PAGO", "despesa")
    fatura = movimento(2, "mp_cartao", 5000, "Pagamento da fatura", "transferencia")
    entrada = movimento(3, "bb_conta", 5000, "Recebimento Pix Cartão", "receita")
    saida = movimento(4, "bb_conta", -5000, "Pix - Enviado", "despesa")
    todas = [pix, fatura, entrada, saida]
    assert encontrar_pares(todas, todas) == [(pix, entrada), (fatura, saida)]


def test_nao_pergunta_de_novo_sobre_o_que_ja_e_transferencia():
    pix = movimento(1, "bb_cartao", -5000, "PIX - MERCADO PAGO", "transferencia")
    fatura = movimento(2, "mp_cartao", 5000, "Pagamento da fatura", "transferencia")
    assert encontrar_pares([fatura], [pix, fatura]) == []


def test_pix_da_conta_que_paga_a_fatura_de_outro_cartao(conexao, tmp_path):
    gravar(conexao, preparar(conexao, EXEMPLOS / "mp_cartao.pdf"))
    csv = extrato_bb(tmp_path, ("02/11/2026", "Pix - Enviado", "MERCADO PAGO", "-50,00", "Saída"))
    novas = gravar(conexao, preparar(conexao, csv))
    todas = banco.listar_importadas(conexao, None, date(2026, 11, 1), date(2026, 11, 30))
    pares = encontrar_pares(novas, todas)
    assert [(a.descricao, b.descricao) for a, b in pares] == [
        ("Pix - Enviado - MERCADO PAGO", "Pagamento da fatura de novembro/2026")
    ]


# --- Inspeção ---

@pytest.mark.parametrize("nome", ["bb_cartao.pdf", "mp_cartao.pdf"])
def test_inspecionar_fatura_nao_revela_dados(nome):
    conteudo = inspecionar(EXEMPLOS / nome).split("Conteúdo")[1]
    for segredo in ("EXEMPLO", "FULANO", "1234", "LANCHE", "CELULAR", "FLORIANOPOLIS", "2026", "19,00", "4700"):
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
