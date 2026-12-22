"""Leitura dos arquivos de cada banco, com os extratos fictícios de `exemplos/`."""

from datetime import date
from pathlib import Path

import pytest

from financas.importadores import ErroDeLeitura, ler_arquivo

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


def resumo(extrato):
    return [(x.data, x.descricao, x.valor_centavos) for x in extrato.lancamentos]


def variante(tmp_path, nome, *trocas):
    """Copia um exemplo trocando trechos, para simular arquivos com problema."""
    conteudo = (EXEMPLOS / nome).read_bytes()
    for antes, depois in trocas:
        assert antes.encode("cp1252") in conteudo or antes.encode() in conteudo
        conteudo = conteudo.replace(antes.encode(), depois.encode())
    caminho = tmp_path / nome
    caminho.write_bytes(conteudo)
    return caminho


# --- Mercado Pago, layout antigo ---

def test_mp_antigo():
    extrato = ler_arquivo(EXEMPLOS / "mp_conta_antigo.csv")
    assert extrato.conta == "mp_conta"
    assert extrato.conferido
    assert resumo(extrato) == [
        (date(2026, 6, 1), "Rendimentos", 12),
        (date(2026, 6, 6), "Transferência Pix recebida FULANO DE TAL", 120000),
        (date(2026, 6, 8), "Pagamento com QR Pix PADARIA EXEMPLO", -3745),
        (date(2026, 6, 8), "Pagamento com QR Pix PADARIA EXEMPLO", -3745),
        (date(2026, 6, 15), "Pagamento de fatura Cartão de crédito", -30000),
    ]


def test_mp_antigo_recusa_arquivo_que_nao_fecha(tmp_path):
    caminho = variante(tmp_path, "mp_conta_antigo.csv", (";-300,00;", ";-299,00;"))
    with pytest.raises(ErroDeLeitura, match="não confere"):
        ler_arquivo(caminho)


# --- Mercado Pago, layout novo ---

def test_mp_novo_converte_para_o_horario_de_brasilia():
    extrato = ler_arquivo(EXEMPLOS / "mp_conta_novo.csv")
    assert extrato.conta == "mp_conta"
    assert not extrato.conferido  # este layout não declara saldo
    assert resumo(extrato) == [
        (date(2026, 7, 1), "available_money", 87),
        (date(2026, 7, 3), "MERCADO EXEMPLO", -123456),
        (date(2026, 7, 10), "FARMACIA EXEMPLO", -4590),  # 23:30 em -04:00 é 00:30 do dia seguinte
    ]


def test_mp_novo_ignora_linha_de_valor_zero(tmp_path):
    caminho = variante(tmp_path, "mp_conta_novo.csv", (";0.87;", ";0.00;"))
    assert len(ler_arquivo(caminho).lancamentos) == 2


# --- Banco do Brasil ---

def test_bb_conta_ignora_linhas_de_saldo():
    extrato = ler_arquivo(EXEMPLOS / "bb_conta.csv")
    assert extrato.conta == "bb_conta"
    assert extrato.conferido
    assert resumo(extrato) == [
        (date(2026, 6, 5), "Recebimento de Proventos - EMPRESA EXEMPLO LTDA", 250000),
        (date(2026, 6, 6), "Pix - Enviado - 06/06 10:32 FULANO DE TAL", -120000),
        (date(2026, 6, 8), "Compra com Cartão - 08/06 12:10 RESTAURANTE EXEMPLO", -3290),
        (date(2026, 6, 10), "Pagto cartão crédito", -45000),
        (date(2026, 6, 12), "BB Rende Fácil - Rende Facil", -50000),
    ]


def test_bb_conta_le_o_numero_do_documento():
    """O arquivo real escreve "N°", com sinal de grau, e não "Nº"."""
    documentos = [x.documento for x in ler_arquivo(EXEMPLOS / "bb_conta.csv").lancamentos]
    assert documentos == ["101", "61001", "880", "900", "9903"]


def test_bb_conta_aceita_saldo_negativo(tmp_path):
    caminho = variante(tmp_path, "bb_conta.csv", ('"1.000,00"', '"-1.000,00"'), ('"1.317,10"', '"-682,90"'))
    assert ler_arquivo(caminho).conferido


def test_bb_conta_usa_o_tipo_quando_o_valor_vem_sem_sinal(tmp_path):
    caminho = variante(tmp_path, "bb_conta.csv", ('"-32,90"', '"32,90"'))
    assert resumo(ler_arquivo(caminho))[2][2] == -3290


def test_bb_conta_recusa_arquivo_que_nao_fecha(tmp_path):
    caminho = variante(tmp_path, "bb_conta.csv", ('"-32,90"', '"-31,90"'))
    with pytest.raises(ErroDeLeitura, match="não confere"):
        ler_arquivo(caminho)


# --- Problemas no arquivo ---

def test_erro_informa_a_linha(tmp_path):
    caminho = variante(tmp_path, "mp_conta_antigo.csv", ("15-06-2026", "99-06-2026"))
    with pytest.raises(ErroDeLeitura, match="linha 9"):
        ler_arquivo(caminho)


@pytest.mark.parametrize("conteudo", [b"", b"a;b;c\n1;2;3\n", b"\x00\x81\x8d\xff"])
def test_formato_desconhecido(tmp_path, conteudo):
    caminho = tmp_path / "outro.csv"
    caminho.write_bytes(conteudo)
    with pytest.raises(ErroDeLeitura, match="não reconhecido"):
        ler_arquivo(caminho)


def test_extrato_sem_lancamentos(tmp_path):
    caminho = tmp_path / "vazio.csv"
    caminho.write_bytes((EXEMPLOS / "mp_conta_novo.csv").read_bytes().splitlines(keepends=True)[0])
    with pytest.raises(ErroDeLeitura, match="nenhum lançamento"):
        ler_arquivo(caminho)


def test_aceita_quebra_de_linha_do_windows_e_marca_de_utf8(tmp_path):
    original = (EXEMPLOS / "mp_conta_antigo.csv").read_bytes()
    caminho = tmp_path / "windows.csv"
    caminho.write_bytes(b"\xef\xbb\xbf" + original.replace(b"\n", b"\r\n"))
    assert len(ler_arquivo(caminho).lancamentos) == 5
