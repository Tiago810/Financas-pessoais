"""Categorias: regras prontas e o que o app aprende com as escolhas da pessoa.

Ordem de preferência: escolha da pessoa para o mesmo estabelecimento, depois regra pronta.
Só escolhas da pessoa (origem "manual") servem de exemplo; o que foi automático, nunca.
"""

import re
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from financas import banco
from financas.conversao import simplificar
from financas.regras import Transacao

DESPESAS = (
    "moradia", "mercado", "restaurantes", "transporte", "saúde", "educação", "lazer", "assinaturas",
    "compras", "cuidados pessoais", "presentes e doações", "encargos", "impostos", "outros",
)
RECEITAS = ("salário", "rendimentos", "reembolsos", "vendas", "presentes e doações", "outros")
CATEGORIAS = {"despesa": DESPESAS, "receita": RECEITAS}

# Só palavras de significado claro: na dúvida, é melhor perguntar do que errar.
# A primeira regra que combinar vence. Os textos chegam em minúsculas e sem acentos.
REGRAS = {
    "despesa": [
        (categoria, re.compile(rf"\b(?:{palavras})\b"))
        for categoria, palavras in (
            ("encargos", r"iof|juros|multa|tarifa|encargos?|anuidade|anui"),
            ("impostos", r"iptu|ipva|darf|receita federal|detran"),
            ("assinaturas", r"netflix|spotify|disney|hbo|globoplay|youtube|icloud|apple com bill|openai|claude"),
            ("compras", r"mercado ?livre|amazon|magalu|shopee|aliexpress|shein"),
            ("restaurantes", r"ifood|ifd|rappi|restaurante|lanchonete|pizzaria|padaria|cafeteria|hamburgueria"),
            ("mercado", r"supermercados?|hipermercados?|mercado(?! pago)|atacad\w+|hortifruti|acougue"),
            ("transporte", r"uber|99app|99pop|cabify|posto|combustive\w+|estacionamento|pedagio|metro|onibus"),
            ("saúde", r"farmacia|drogaria|drogasil|hospital|clinica|laboratorio|odonto\w*|unimed"),
            ("educação", r"livraria|faculdade|universidade|udemy|alura|coursera|papelaria"),
            ("moradia", r"aluguel|condominio|celesc|casan|energia|internet"),
            ("lazer", r"cinema|cinemark|teatro|steam|playstation|ingresso\w*"),
        )
    ],
    "receita": [
        ("salário", re.compile(r"\b(?:salario|proventos|folha de pagamento)\b")),
        ("rendimentos", re.compile(r"\b(?:rendimentos?|juros)\b")),
        ("reembolsos", re.compile(r"\b(?:reembolso|devolucao)\b")),
    ],
}

DATA_OU_HORA = re.compile(r"\b\d{2}/\d{2}\b|\b\d{2}:\d{2}\b")
SO_NUMEROS = re.compile(r"(?<!\S)[\d./-]+(?!\S)")
TIPO_DE_OPERACAO = re.compile(
    r"^(?:compra com cartao|pagamento com qr pix|transferencia pix (?:enviada|recebida)|"
    r"pix ?-? ?(?:enviado|recebido)?|estorno)(?=\s|-|$)[\s-]*"
)


def estabelecimento(descricao: str) -> str:
    """O que identifica o lugar ou a pessoa, sem data, hora, documento e tipo de operação."""
    texto = simplificar(descricao)
    limpo = " ".join(SO_NUMEROS.sub(" ", DATA_OU_HORA.sub(" ", texto)).split())
    limpo = TIPO_DE_OPERACAO.sub("", limpo).strip(" -")
    return limpo or texto


def regra_pronta(t: Transacao) -> str | None:
    texto = simplificar(t.descricao)
    for categoria, padrao in REGRAS.get(t.tipo, []):
        if padrao.search(texto):
            return categoria
    return None


def categorizar(conexao: sqlite3.Connection) -> int:
    """Preenche o que está sem categoria e devolve quantos lançamentos mudaram."""
    exemplos: defaultdict[tuple[str, str], Counter] = defaultdict(Counter)
    for t in banco.listar_categorizadas_a_mao(conexao):
        exemplos[t.tipo, estabelecimento(t.descricao)][t.categoria] += 1

    ids: defaultdict[str, list[int]] = defaultdict(list)
    for t in banco.listar_sem_categoria(conexao):
        escolhas = exemplos.get((t.tipo, estabelecimento(t.descricao)))
        categoria = escolhas.most_common(1)[0][0] if escolhas else regra_pronta(t)
        if categoria:
            ids[categoria].append(t.id)
    for categoria, lista in ids.items():
        banco.definir_categoria(conexao, lista, categoria, "regra")
    return sum(map(len, ids.values()))


@dataclass(frozen=True)
class Grupo:
    tipo: str
    nome: str
    transacoes: list[Transacao]

    @property
    def total_centavos(self) -> int:
        return sum(t.valor_centavos for t in self.transacoes)


def agrupar_pendentes(transacoes: Iterable[Transacao]) -> list[Grupo]:
    """Um grupo por estabelecimento, do maior valor para o menor: o mais importante vem antes."""
    grupos: defaultdict[tuple[str, str], list[Transacao]] = defaultdict(list)
    for t in transacoes:
        grupos[t.tipo, estabelecimento(t.descricao)].append(t)
    return sorted((Grupo(*chave, lista) for chave, lista in grupos.items()), key=lambda g: -abs(g.total_centavos))


def somar_despesas(transacoes: Iterable[Transacao]) -> list[tuple[str, int]]:
    """Total gasto por categoria, do maior para o menor. Estornos descontam."""
    totais: Counter[str] = Counter()
    for t in transacoes:
        if t.tipo == "despesa":
            totais[t.categoria or "sem categoria"] -= t.valor_centavos
    return totais.most_common()
