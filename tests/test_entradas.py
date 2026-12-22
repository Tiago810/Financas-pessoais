"""Conversão do texto digitado em valor e mês."""

import pytest

from funcoes import converter_mes, converter_valor


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("2500", 2500.0),
        ("2500,00", 2500.0),
        ("187.50", 187.5),
        ("2.500", 2500.0),  # três dígitos após o ponto: milhar, como no Brasil
        ("2.500,75", 2500.75),
        ("1.234.567,8", 1234567.8),
        (" R$ 18,75 ", 18.75),
    ],
)
def test_converte_valor(texto, esperado):
    assert converter_valor(texto) == esperado


@pytest.mark.parametrize("texto", ["", "abc", "0", "0,00", "-10", "nan", "inf", "1,2,3", "10,999", "1e3", "25.00,5"])
def test_recusa_valor(texto):
    with pytest.raises(ValueError):
        converter_valor(texto)


@pytest.mark.parametrize("texto", ["2026-06", "2026-6", " 2026-06 "])
def test_converte_mes(texto):
    assert converter_mes(texto) == "2026-06"


@pytest.mark.parametrize("texto", ["", "junho", "2026-13", "06-2026", "2026"])
def test_recusa_mes(texto):
    with pytest.raises(ValueError):
        converter_mes(texto)
