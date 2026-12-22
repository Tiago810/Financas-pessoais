"""Texto digitado ou lido de arquivo <-> valores que o app guarda."""

from datetime import date

import pytest

from financas.conversao import converter_centavos, converter_data, converter_mes, formatar_centavos


@pytest.mark.parametrize(
    ("texto", "centavos"),
    [
        ("2500", 250000),
        ("2500,00", 250000),
        ("187.50", 18750),
        ("187.5", 18750),
        ("2.500", 250000),  # três dígitos após o ponto: milhar, como no Brasil
        ("2.500,75", 250075),
        ("1.234.567,8", 123456780),
        (" R$ 18,75 ", 1875),
        ("0,07", 7),
        ("1,15", 115),  # em float, 1.15 * 100 = 114.99999999999999
    ],
)
def test_converte_valor_para_centavos(texto, centavos):
    assert converter_centavos(texto) == centavos


@pytest.mark.parametrize(
    "texto",
    ["", "abc", "0", "0,00", "-10", "nan", "inf", "1,2,3", "10,999", "1e3", "25.00,5", "99999999999999999999"],
)
def test_recusa_valor(texto):
    with pytest.raises(ValueError):
        converter_centavos(texto)


@pytest.mark.parametrize(
    ("centavos", "texto"),
    [(250075, "R$ 2.500,75"), (7, "R$ 0,07"), (0, "R$ 0,00"), (-1875, "-R$ 18,75"), (123456780, "R$ 1.234.567,80")],
)
def test_formata_centavos(centavos, texto):
    assert formatar_centavos(centavos) == texto


@pytest.mark.parametrize("texto", ["2026-06", "2026-6", " 2026-06 "])
def test_converte_mes(texto):
    assert converter_mes(texto) == "2026-06"


@pytest.mark.parametrize("texto", ["", "junho", "2026-13", "06-2026", "2026"])
def test_recusa_mes(texto):
    with pytest.raises(ValueError):
        converter_mes(texto)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("5", date(2026, 6, 5)), (" 05 ", date(2026, 6, 5)), ("10/07/2026", date(2026, 7, 10))],
)
def test_converte_data_completa_ou_so_o_dia(texto, esperado):
    assert converter_data(texto, mes="2026-06") == esperado


@pytest.mark.parametrize("texto", ["", "31", "0", "abc", "31/02/2026", "2026-06-05"])
def test_recusa_data(texto):
    with pytest.raises(ValueError):
        converter_data(texto, mes="2026-06")  # junho tem 30 dias
