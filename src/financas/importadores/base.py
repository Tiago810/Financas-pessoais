"""O que todo importador devolve e as ferramentas que eles compartilham."""

import csv
import io
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date


class ErroDeLeitura(Exception):
    """O arquivo não pôde ser lido com segurança. A mensagem é mostrada ao usuário."""


@dataclass(frozen=True)
class Lancamento:
    data: date
    descricao: str
    valor_centavos: int  # positivo entra, negativo sai
    documento: str = ""


@dataclass(frozen=True)
class Extrato:
    conta: str
    lancamentos: list[Lancamento]
    # Soma que o próprio arquivo declara. None: ele não traz essa informação.
    total_declarado: int | None = None

    @property
    def total_lido(self) -> int:
        return sum(x.valor_centavos for x in self.lancamentos)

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
