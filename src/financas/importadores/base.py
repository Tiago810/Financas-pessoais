"""O que todo importador devolve e as ferramentas que eles compartilham."""

import csv
import io
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Self


class ErroDeLeitura(Exception):
    """O arquivo não pôde ser lido com segurança. A mensagem é mostrada ao usuário."""


@dataclass(frozen=True)
class Lancamento:
    data: date
    descricao: str
    valor_centavos: int  # positivo entra, negativo sai
    documento: str = ""
    parcela: int | None = None
    total_parcelas: int | None = None
    pagamento: bool = False  # pagamento da fatura anterior: não é gasto nem receita

    def com_sinal_trocado(self) -> Self:
        return replace(self, valor_centavos=-self.valor_centavos)


@dataclass(frozen=True)
class Extrato:
    conta: str
    lancamentos: list[Lancamento]
    # Soma que o próprio arquivo declara. None: ele não traz essa informação.
    total_declarado: int | None = None
    # AAAA-MM. None: cada lançamento pertence ao mês da própria data.
    mes_referencia: str | None = None

    @property
    def total_lido(self) -> int:
        return sum(x.valor_centavos for x in self.lancamentos if not x.pagamento)

    @property
    def conferido(self) -> bool:
        return self.total_declarado is not None and self.total_declarado == self.total_lido


Linha = dict[str, str]


def ler_tabela(texto: str, separador: str, colunas: set[str]) -> Iterator[tuple[int, Linha]]:
    """Procura o cabeçalho que contém `colunas` e devolve (número da linha, campos)."""
    leitor = csv.reader(io.StringIO(texto, newline=""), delimiter=separador)
    cabecalho = None
    for campos in leitor:
        campos = [c.strip() for c in campos]
        if cabecalho is None:
            if colunas <= set(campos):
                cabecalho = campos
        elif any(campos):
            yield leitor.line_num, dict(zip(cabecalho, campos, strict=False))


def tem_cabecalho(texto: str, separador: str, colunas: set[str]) -> bool:
    linhas = csv.reader(texto.splitlines()[:10], delimiter=separador)
    return any(colunas <= {c.strip() for c in campos} for campos in linhas)


def converter_linhas[T](linhas: Iterator[tuple[int, Linha]], converter: Callable[[Linha], T | None]) -> list[T]:
    """Converte cada linha; None descarta a linha, e um erro informa onde aconteceu."""
    resultado = []
    for numero, linha in linhas:
        try:
            item = converter(linha)
        except (ValueError, KeyError) as erro:
            raise ErroDeLeitura(f"linha {numero}: {erro}") from erro
        if item is not None:
            resultado.append(item)
    return resultado


# Uma compra pode ser lançada com data um pouco posterior ao fechamento.
TOLERANCIA = timedelta(days=5)


def deduzir_data(dia: int, mes: int, fechamento: date, parcela: int = 1) -> date:
    """As faturas trazem a data sem o ano: usa a mais recente que caiba na fatura.

    A parcela 3 está na segunda fatura depois da compra, então procura dois meses antes.
    """
    limite = fechamento + TOLERANCIA
    meses = limite.year * 12 + limite.month - 1 - (parcela - 1)
    ano_limite, mes_limite = divmod(meses, 12)
    for ano in range(ano_limite, ano_limite - 9, -1):  # 9: 29/02 pode levar até 8 anos para se repetir
        try:
            data = date(ano, mes, dia)
        except ValueError:
            continue  # 29/02 em ano comum
        if (data.year, data.month - 1, data.day) <= (ano_limite, mes_limite, limite.day):
            return data
    raise ValueError(f"data inválida: {dia:02}/{mes:02}")
