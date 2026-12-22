"""Conversão entre texto (digitado ou lido de arquivos) e os valores que o app guarda.

Toda função `converter_*` levanta ValueError quando o texto não serve.
"""

import re
import unicodedata
from datetime import date, datetime

# 2500 | 2.500 | 2.500,75 | 2500,75 (formato brasileiro)
VALOR_BR = re.compile(r"(?P<inteiro>\d+|\d{1,3}(?:\.\d{3})+)(?:,(?P<decimal>\d{1,2}))?")
# 187.5 | 187.50 (ponto como decimal)
VALOR_PONTO = re.compile(r"(?P<inteiro>\d+)\.(?P<decimal>\d{1,2})")

LIMITE_CENTAVOS = 100_000_000_000  # R$ 1 bilhão: acima disso, é erro de digitação


def converter_centavos(texto: str) -> int:
    """Lê o valor sem passar por float, que não representa centavos com exatidão."""
    limpo = texto.strip().removeprefix("R$").strip()
    centavos = _centavos(VALOR_BR.fullmatch(limpo) or VALOR_PONTO.fullmatch(limpo), texto)
    if not 0 < centavos < LIMITE_CENTAVOS:
        raise ValueError(f"valor fora do limite: {texto!r}")
    return centavos


def _centavos(partes: re.Match | None, texto: str) -> int:
    if not partes:
        raise ValueError(f"valor inválido: {texto!r}")
    inteiro = partes["inteiro"].replace(".", "")
    decimal = (partes["decimal"] or "").ljust(2, "0")  # "5" em "187.5" são 50 centavos
    return int(inteiro + decimal)


def _separar_sinal(texto: str) -> tuple[int, str]:
    """Aceita o sinal antes ou depois do R$: '-R$ 10,00' e 'R$ -10,00'."""
    limpo = re.sub(r"R\$|\s", "", texto)
    return (-1, limpo[1:]) if limpo.startswith("-") else (1, limpo.removeprefix("+"))


def converter_centavos_com_sinal(texto: str) -> int:
    """Valores de arquivos em formato brasileiro: '-1.234,56'. Aceita zero."""
    sinal, limpo = _separar_sinal(texto)
    return sinal * _centavos(VALOR_BR.fullmatch(limpo), texto)


def converter_decimal_com_ponto(texto: str) -> int:
    """Valores de arquivos com ponto decimal: '-1234.56'. Aceita zero."""
    sinal, limpo = _separar_sinal(texto)
    return sinal * _centavos(re.fullmatch(r"(?P<inteiro>\d+)(?:\.(?P<decimal>\d{1,2}))?", limpo), texto)


def formatar_centavos(centavos: int) -> str:
    reais, resto = divmod(abs(centavos), 100)
    sinal = "-" if centavos < 0 else ""
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{resto:02}"


def converter_mes(texto: str) -> str:
    """Devolve sempre AAAA-MM: '2026-6' e '2026-06' são o mesmo mês."""
    return mes_da_data(datetime.strptime(texto.strip(), "%Y-%m").date())


def mes_da_data(data: date) -> str:
    return f"{data.year:04}-{data.month:02}"


def converter_data(texto: str, mes: str) -> date:
    """Aceita DD/MM/AAAA ou só o dia, que vale para o `mes` (AAAA-MM) informado."""
    texto = texto.strip()
    if re.fullmatch(r"\d{1,2}", texto):
        ano, numero_mes = mes.split("-")
        return date(int(ano), int(numero_mes), int(texto))
    return datetime.strptime(texto, "%d/%m/%Y").date()


def formatar_data(data: date) -> str:
    return f"{data.day:02}/{data.month:02}/{data.year:04}"


def simplificar(texto: str) -> str:
    """Minúsculas, sem acentos e com espaços simples, para comparar textos."""
    sem_acentos = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return " ".join(sem_acentos.casefold().split())


def converter_texto(texto: str) -> str:
    if not texto.strip():
        raise ValueError("texto vazio")
    return texto.strip()
