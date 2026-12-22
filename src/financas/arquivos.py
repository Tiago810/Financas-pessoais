"""Trabalho com vários arquivos: encontrar, abrir com senha e verificar sem gravar."""

import hashlib
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from financas.conversao import mes_da_data
from financas.importadores import ErroDeLeitura, Extrato, PedirSenha, ler_arquivo
from financas.inspecao import esconder

EXTENSOES = {".csv", ".pdf"}
CONTAS = {
    "bb_conta": "Banco do Brasil (conta)",
    "bb_cartao": "Banco do Brasil (cartão)",
    "mp_conta": "Mercado Pago (conta)",
    "mp_cartao": "Mercado Pago (cartão)",
}


def encontrar_arquivos(caminhos: Iterable[Path]) -> tuple[list[Path], list[Path]]:
    """Troca cada pasta pelos arquivos dela. Devolve (para ler, ignorados)."""
    ler: list[Path] = []
    ignorados: list[Path] = []
    for caminho in caminhos:
        if not caminho.is_dir():
            ler.append(caminho)  # indicado pela pessoa: se não servir, o erro explica
            continue
        for arquivo in sorted(caminho.rglob("*")):
            if arquivo.is_file() and not arquivo.name.startswith("."):
                (ler if arquivo.suffix.lower() in EXTENSOES else ignorados).append(arquivo)
    return list(dict.fromkeys(ler)), ignorados


class Senhas:
    """Tenta primeiro as senhas já digitadas. Elas só existem enquanto o programa roda."""

    def __init__(self, digitar: PedirSenha):
        self._digitar = digitar
        self._conhecidas: list[str] = []

    def para_arquivo(self) -> PedirSenha:
        a_tentar = list(self._conhecidas)

        def pedir(mensagem: str) -> str:
            if a_tentar:
                return a_tentar.pop()  # a mais recente primeiro
            senha = self._digitar(mensagem)
            if senha:
                self._conhecidas.append(senha)
            return senha
        return pedir


def sem_dados(mensagem: str) -> str:
    """Esconde valores e trechos do arquivo citados numa mensagem de erro."""
    return re.sub(r"R\$ [\d.,]+\d|'[^']*'", lambda trecho: esconder(trecho[0]).replace("X$", "R$"), mensagem)


def verificar(arquivos: list[Path], senhas: Senhas, avisar: Callable[[str], None]) -> bool:
    """Lê tudo, sem gravar. O relatório não traz nomes nem valores, então pode ser compartilhado."""
    meses: defaultdict[str, set[str]] = defaultdict(set)
    vistos: dict[str, Path] = {}
    certos = recusados = 0
    for caminho in arquivos:
        try:
            hash_ = hashlib.sha256(caminho.read_bytes()).hexdigest()
            if hash_ in vistos:
                avisar(f"repetido  {caminho.name}: igual a {vistos[hash_].name}")
                continue
            vistos[hash_] = caminho
            extrato = ler_arquivo(caminho, senhas.para_arquivo())
        except ErroDeLeitura as erro:
            recusados += 1
            avisar(f"recusado  {caminho.name}: {sem_dados(str(erro))}")
        except OSError as erro:
            recusados += 1
            avisar(f"recusado  {caminho.name}: não foi possível abrir ({erro.strerror})")
        else:
            certos += 1
            do_arquivo = sorted(_meses(extrato))
            meses[extrato.conta].update(do_arquivo)
            periodo = " a ".join(dict.fromkeys((do_arquivo[0], do_arquivo[-1])))
            soma = "soma confere" if extrato.conferido else "sem saldos"
            avisar(
                f"ok        {CONTAS[extrato.conta]:<24}  {periodo:<7}  {soma:<14}  "
                f"{len(extrato.lancamentos):>2} lançamentos  {caminho.name}"
            )
    avisar(f"\n{certos} ok, {recusados} recusados")
    for conta, com_dados in sorted(meses.items()):
        primeiro, ultimo = min(com_dados), max(com_dados)
        faltam = [mes for mes in _intervalo(primeiro, ultimo) if mes not in com_dados]
        situacao = f"faltam {', '.join(faltam)}" if faltam else "sem meses faltando"
        avisar(f"{CONTAS[conta]}: {primeiro} a {ultimo}, {situacao}")
    return recusados == 0


def _meses(extrato: Extrato) -> set[str]:
    if extrato.mes_referencia:
        return {extrato.mes_referencia}
    return {mes_da_data(x.data) for x in extrato.lancamentos}


def _intervalo(primeiro: str, ultimo: str) -> Iterator[str]:
    ano, mes = map(int, primeiro.split("-"))
    while (atual := f"{ano}-{mes:02}") <= ultimo:
        yield atual
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
