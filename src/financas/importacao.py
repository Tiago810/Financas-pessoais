"""Leva um arquivo até o banco: primeiro prepara, depois grava o que a pessoa aprovou."""

import hashlib
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from financas import banco
from financas.conversao import mes_da_data
from financas.importadores import Extrato, PedirSenha, ler_arquivo
from financas.regras import Importacao, Transacao, definir_tipo


class ArquivoJaImportado(Exception):
    pass


@dataclass(frozen=True)
class Preparo:
    importacao: Importacao
    extrato: Extrato
    novas: list[Transacao]
    repetidas: list[Transacao]  # já estão no banco
    suspeitas: list[Transacao]  # mesmo dia e valor de outra já gravada, com descrição diferente


def preparar(conexao: sqlite3.Connection, caminho: Path, pedir_senha: PedirSenha | None = None) -> Preparo:
    hash_ = hashlib.sha256(caminho.read_bytes()).hexdigest()
    if banco.arquivo_ja_importado(conexao, hash_):
        raise ArquivoJaImportado
    extrato = ler_arquivo(caminho, pedir_senha)
    datas = [x.data for x in extrato.lancamentos]
    importacao = Importacao(
        caminho.name, hash_, extrato.conta, min(datas), max(datas), extrato.total_declarado, extrato.total_lido
    )
    gravadas = banco.listar_importadas(conexao, extrato.conta, min(datas), max(datas))
    return Preparo(importacao, extrato, *_separar(_transacoes(extrato), gravadas))


def gravar(conexao: sqlite3.Connection, preparo: Preparo, incluir_suspeitas: bool = False) -> list[Transacao]:
    """Grava tudo ou nada e devolve o que foi gravado."""
    escolhidas = preparo.novas + (preparo.suspeitas if incluir_suspeitas else [])
    return banco.importar(conexao, preparo.importacao, escolhidas)


def _transacoes(extrato: Extrato) -> list[Transacao]:
    vezes: Counter[tuple] = Counter()
    transacoes = []
    for x in extrato.lancamentos:
        identidade = (extrato.conta, x.data.isoformat(), x.valor_centavos, x.descricao, x.documento)
        if x.parcela:  # cada parcela vem com a data da compra e é um lançamento próprio
            identidade += (x.parcela, x.total_parcelas)
        # A ordem distingue gastos idênticos no mesmo dia, como duas passagens de ônibus.
        chave = hashlib.sha256(repr((*identidade, vezes[identidade])).encode()).hexdigest()
        vezes[identidade] += 1
        transacoes.append(Transacao(
            conta=extrato.conta,
            data=x.data,
            mes_referencia=extrato.mes_referencia or mes_da_data(x.data),
            descricao=x.descricao,
            valor_centavos=x.valor_centavos,
            tipo="transferencia" if x.pagamento else definir_tipo(extrato.conta, x.descricao, x.valor_centavos),
            parcela=x.parcela,
            total_parcelas=x.total_parcelas,
            chave=chave,
        ))
    return transacoes


def _separar(transacoes: list[Transacao], gravadas: list[Transacao]) -> tuple[list, list, list]:
    chaves_gravadas = {t.chave for t in gravadas}
    chaves_lidas = {t.chave for t in transacoes}
    # Gravadas que este arquivo não reconhece: podem ser as mesmas, com outra descrição.
    sem_par = Counter((t.data, t.valor_centavos, t.parcela) for t in gravadas if t.chave not in chaves_lidas)
    novas, repetidas, suspeitas = [], [], []
    for t in transacoes:
        if t.chave in chaves_gravadas:
            repetidas.append(t)
        elif sem_par[t.data, t.valor_centavos, t.parcela] > 0:
            sem_par[t.data, t.valor_centavos, t.parcela] -= 1
            suspeitas.append(t)
        else:
            novas.append(t)
    return novas, repetidas, suspeitas
