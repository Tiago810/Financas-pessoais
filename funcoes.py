import json
import glob
import re
import sqlite3
from datetime import datetime

def carregar_arquivo_json():
    tipo=input('Digite a extenção do arquivo que deseja carregar, ou "sair" para encerrar o programa: ')
    print()
    if tipo=='sair' : exit()
    arquivos=glob.glob(f'*.{tipo}')
    if len(arquivos)==0:
        print(f'Nenhum arquivo .{tipo} encontrado. ')
        tipo=input('Digite a extenção do arquivo que deseja carregar, ou "novo" para criar um novo arquivo: ')
        if tipo=='novo' : return 0
        arquivos=glob.glob(f'*.{tipo}')
    for indice,item in enumerate(arquivos) : print(f'{indice+1}) {item}')
    indice_arquivo=int(input('\nDigite o número do arquivo a ser selecionado: '))-1
    arquivo_selecionado=arquivos[indice_arquivo]
    with open(arquivo_selecionado,'r',encoding="utf-8") as arquivo:
        dados=json.load(arquivo)
        return dados,arquivo_selecionado
    
def salvar_arquivo_json(dados,nome_arquivo):
    with open(nome_arquivo,'w',encoding="utf-8") as arquivo:
        json.dump(dados,arquivo,indent=4,ensure_ascii=False)


def criar_db(nome_db, comando):
    """Abre ou cria o banco. Se não conseguir, quem chamou recebe o sqlite3.Error."""
    conexao = sqlite3.connect(nome_db)
    try:
        conexao.executescript(comando)
        conexao.commit()
    finally:
        conexao.close()


def editar_dados_db(nome_db, comando, parametros):
    conexao = sqlite3.connect(nome_db)
    try:
        conexao.execute(comando, parametros)
        conexao.commit()
        print('\nDados editados com sucesso!')
    finally:
        conexao.close()


def consultar_dados_db(nome_db, comando, parametros):
    conexao = sqlite3.connect(nome_db)
    try:
        return conexao.execute(comando, parametros).fetchall()
    finally:
        conexao.close()


# --- Conversão do texto digitado ---

# 2500 | 2.500 | 2.500,75 | 2500,75 (formato brasileiro)
VALOR_BR = re.compile(r'(\d+|\d{1,3}(\.\d{3})+)(,\d{1,2})?')
# 187.5 | 187.50 (ponto como decimal)
VALOR_PONTO = re.compile(r'\d+\.\d{1,2}')


def converter_valor(texto):
    texto = texto.strip().removeprefix('R$').strip()
    if VALOR_BR.fullmatch(texto):
        valor = float(texto.replace('.', '').replace(',', '.'))
    elif VALOR_PONTO.fullmatch(texto):
        valor = float(texto)
    else:
        raise ValueError(f'valor inválido: {texto!r}')
    if valor == 0:
        raise ValueError('o valor precisa ser maior que zero')
    return valor


def converter_mes(texto):
    """Devolve sempre AAAA-MM: '2026-6' e '2026-06' são o mesmo mês."""
    data = datetime.strptime(texto.strip(), '%Y-%m')
    return f'{data.year:04}-{data.month:02}'


# --- Perguntas: repetem até receber uma resposta válida ---

def perguntar(mensagem, converter, erro, atual=None):
    """Se `atual` for informado, Enter mantém esse valor."""
    while True:
        texto = input(mensagem)
        if atual is not None and not texto.strip():
            return atual
        try:
            return converter(texto)
        except ValueError:
            print(f'\n{erro}')


def converter_texto(texto):
    if not texto.strip():
        raise ValueError('texto vazio')
    return texto.strip()


def perguntar_opcao(mensagem, opcoes, erro='Opção inválida, digite novamente.'):
    def converter(texto):
        opcao = int(texto)
        if opcao not in opcoes:
            raise ValueError('fora das opções')
        return opcao
    return perguntar(mensagem, converter, erro)


def perguntar_valor(mensagem, atual=None):
    return perguntar(mensagem, converter_valor, 'Valor inválido. Exemplos: 1000 ou 2.500,75', atual)


def perguntar_mes(mensagem, atual=None):
    return perguntar(mensagem, converter_mes, 'Mês inválido, use o formato AAAA-MM.', atual)
