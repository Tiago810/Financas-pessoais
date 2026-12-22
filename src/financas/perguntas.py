"""Perguntas no terminal: repetem até receber uma resposta válida."""

from collections.abc import Callable, Iterable
from datetime import date

from financas.categorias import CATEGORIAS
from financas.conversao import converter_centavos, converter_data, converter_texto


class Encerrar(Exception):
    """A pessoa quer parar uma sequência de perguntas."""


def perguntar[T](mensagem: str, converter: Callable[[str], T], erro: str, atual: T | None = None) -> T:
    """Se `atual` for informado, Enter devolve esse valor."""
    while True:
        texto = input(mensagem)
        if atual is not None and not texto.strip():
            return atual
        try:
            return converter(texto)
        except ValueError:
            print(f"\n{erro}")


def perguntar_opcao(mensagem: str, opcoes: Iterable[int], erro: str = "Opção inválida, digite novamente.") -> int:
    def converter(texto: str) -> int:
        opcao = int(texto)
        if opcao not in opcoes:
            raise ValueError("fora das opções")
        return opcao
    return perguntar(mensagem, converter, erro)


def perguntar_descricao(mensagem: str, atual: str | None = None) -> str:
    return perguntar(mensagem, converter_texto, "A descrição não pode ficar vazia.", atual)


def perguntar_valor(mensagem: str, atual: int | None = None) -> int:
    return perguntar(mensagem, converter_centavos, "Valor inválido. Exemplos: 1000 ou 2.500,75", atual)


def perguntar_data(mensagem: str, mes: str, atual: date | None = None) -> date:
    return perguntar(
        mensagem,
        lambda texto: converter_data(texto, mes),
        "Data inválida. Digite só o dia (5) ou a data completa (05/06/2026).",
        atual,
    )


def confirmar(mensagem: str) -> bool:
    respostas = {"s": True, "sim": True, "n": False, "nao": False, "não": False}

    def converter(texto: str) -> bool:
        if texto.strip().lower() not in respostas:
            raise ValueError("resposta desconhecida")
        return respostas[texto.strip().lower()]
    return perguntar(f"{mensagem} (s/n): ", converter, "Responda s ou n.")


def exibir_menu(*opcoes: str) -> int:
    print(60 * "=")
    for numero, opcao in enumerate(opcoes, start=1):
        print(f"{numero}) {opcao}")
    print(60 * "=")
    return perguntar_opcao("\nDigite a opção desejada: ", range(1, len(opcoes) + 1))


def exibir_categorias(tipo: str) -> None:
    print("  ".join(f"{n}) {nome}" for n, nome in enumerate(CATEGORIAS[tipo], start=1)))


def perguntar_categoria(mensagem: str, tipo: str, atual: str | None = None) -> str | None:
    """Enter devolve `atual`; 0 levanta Encerrar."""
    categorias = CATEGORIAS[tipo]
    while True:
        texto = input(mensagem).strip()
        if not texto:
            return atual
        if texto == "0":
            raise Encerrar
        if texto.isdecimal() and int(texto) <= len(categorias):
            return categorias[int(texto) - 1]
        print("\nOpção inválida, digite novamente.")
