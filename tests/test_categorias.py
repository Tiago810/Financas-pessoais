"""Regras de categoria e o que o app aprende com as escolhas da pessoa."""

from datetime import date

import pytest

from financas import banco
from financas.categorias import DESPESAS, RECEITAS, agrupar_pendentes, categorizar, estabelecimento, regra_pronta
from financas.regras import Transacao


def transacao(descricao, centavos=-1000, tipo="despesa", **outros):
    return Transacao("bb_conta", date(2026, 11, 3), "2026-11", descricao, centavos, tipo, **outros)


@pytest.fixture
def conexao(tmp_path):
    conexao = banco.abrir(tmp_path / "financas.db")
    yield conexao
    conexao.close()


# --- Estabelecimento: o que identifica o mesmo lugar em descrições diferentes ---

@pytest.mark.parametrize(
    ("descricao", "esperado"),
    [
        ("Compra com Cartão - 08/06 12:10 PADARIA EXEMPLO", "padaria exemplo"),
        ("Compra com Cartão - 21/07 08:02 PADARIA EXEMPLO", "padaria exemplo"),
        ("Pix - Enviado - 06/06 10:32 FULANO DE TAL", "fulano de tal"),
        ("Pix - Recebido - 06/06 10:32 12345678900 FULANO DE TAL", "fulano de tal"),
        ("Pagamento com QR Pix PADARIA EXEMPLO", "padaria exemplo"),
        ("PIX - FULANO DE TAL", "fulano de tal"),
        ("LOJA*EXEMPLO 0042", "loja*exemplo"),
        ("99*CORRIDA", "99*corrida"),
        ("Pagto conta - 123456", "pagto conta"),
        ("123456", "123456"),  # sem nada além de números, mantém para não misturar tudo
    ],
)
def test_estabelecimento(descricao, esperado):
    assert estabelecimento(descricao) == esperado


# --- Regras prontas ---

@pytest.mark.parametrize(
    ("descricao", "categoria"),
    [
        ("IOF do rotativo", "encargos"),
        ("Juros de mora", "encargos"),
        ("ANUIDADE DIFERENCIADA", "encargos"),
        ("DESC DIFERENC ANUI.", "encargos"),
        ("NETFLIX.COM SAO PAULO", "assinaturas"),
        ("IFD*IFOOD CLUB", "restaurantes"),
        ("UBER *TRIP", "transporte"),
        ("SUPERMERCADO EXEMPLO", "mercado"),
        ("DROGARIA EXEMPLO", "saúde"),
        ("POSTO EXEMPLO", "transporte"),
        ("LOJA QUALQUER", None),
        ("MERCADO PAGO", None),  # é o banco, não um supermercado
        ("MERCADOLIVRE*VENDEDOR", "compras"),
        ("SUPERLOJA", None),
    ],
)
def test_regra_pronta_de_despesa(descricao, categoria):
    assert regra_pronta(transacao(descricao)) == categoria


def test_regra_pronta_de_receita():
    assert regra_pronta(transacao("Rendimentos", 12, "receita")) == "rendimentos"
    assert regra_pronta(transacao("Recebimento de Proventos - EMPRESA", 250000, "receita")) == "salário"
    assert regra_pronta(transacao("SUPERMERCADO EXEMPLO", 1000, "receita")) is None


def test_regras_prontas_so_usam_categorias_da_lista():
    from financas.categorias import REGRAS

    for tipo, lista in (("despesa", DESPESAS), ("receita", RECEITAS)):
        assert {categoria for categoria, _ in REGRAS[tipo]} <= set(lista)


# --- Categorização no banco ---

def test_categoriza_pelas_regras_e_ignora_transferencias(conexao):
    banco.inserir(conexao, transacao("Juros de mora"))
    banco.inserir(conexao, transacao("Juros de mora", tipo="transferencia"))
    banco.inserir(conexao, transacao("LOJA QUALQUER"))
    assert categorizar(conexao) == 1
    assert [(t.categoria, t.categoria_origem) for t in banco.listar(conexao, "2026-11")] == [
        ("encargos", "regra"), (None, None), (None, None),
    ]


def test_aprende_com_a_escolha_da_pessoa(conexao):
    id_ = banco.inserir(conexao, transacao("Compra com Cartão - 01/11 10:00 ZE DA ESQUINA"))
    banco.definir_categoria(conexao, [id_], "restaurantes", "manual")
    banco.inserir(conexao, transacao("Compra com Cartão - 09/11 18:30 ZE DA ESQUINA"))
    assert categorizar(conexao) == 1
    nova = banco.listar(conexao, "2026-11")[1]
    assert (nova.categoria, nova.categoria_origem) == ("restaurantes", "regra")


def test_escolha_da_pessoa_vale_mais_que_a_regra_pronta(conexao):
    id_ = banco.inserir(conexao, transacao("POSTO EXEMPLO"))
    banco.definir_categoria(conexao, [id_], "restaurantes", "manual")
    banco.inserir(conexao, transacao("POSTO EXEMPLO"))
    categorizar(conexao)
    assert banco.listar(conexao, "2026-11")[1].categoria == "restaurantes"


def test_escolhas_diferentes_vale_a_mais_comum(conexao):
    for categoria in ("lazer", "lazer", "compras"):
        id_ = banco.inserir(conexao, transacao("LOJA QUALQUER"))
        banco.definir_categoria(conexao, [id_], categoria, "manual")
    banco.inserir(conexao, transacao("LOJA QUALQUER"))
    categorizar(conexao)
    assert banco.listar(conexao, "2026-11")[-1].categoria == "lazer"


def test_nao_aprende_com_o_que_foi_automatico(conexao):
    """Senão um erro da regra viraria exemplo e se espalharia."""
    banco.inserir(conexao, transacao("LOJA QUALQUER", categoria="compras", categoria_origem="modelo"))
    banco.inserir(conexao, transacao("LOJA QUALQUER"))
    assert categorizar(conexao) == 0


def test_categorizar_nao_muda_o_que_ja_tem_categoria(conexao):
    banco.inserir(conexao, transacao("Juros de mora", categoria="outros", categoria_origem="manual"))
    assert categorizar(conexao) == 0
    assert banco.listar(conexao, "2026-11")[0].categoria == "outros"


def test_receita_e_despesa_do_mesmo_nome_nao_se_misturam(conexao):
    id_ = banco.inserir(conexao, transacao("FULANO", 5000, "receita"))
    banco.definir_categoria(conexao, [id_], "reembolsos", "manual")
    banco.inserir(conexao, transacao("FULANO", -5000))
    assert categorizar(conexao) == 0


def test_agrupa_pendentes_pelo_maior_valor(conexao):
    for descricao, centavos in (("PADARIA A 01", -1000), ("LOJA B", -5000), ("PADARIA A 02", -2000)):
        banco.inserir(conexao, transacao(descricao, centavos))
    grupos = agrupar_pendentes(banco.listar_sem_categoria(conexao))
    assert [(g.nome, len(g.transacoes), g.total_centavos) for g in grupos] == [("loja b", 1, -5000), ("padaria a", 2, -3000)]
