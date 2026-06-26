import json
import glob
import sqlite3
import os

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

def criar_db (nome_db,comando):
    try:
        conexao=sqlite3.connect(nome_db)
        cursor=conexao.cursor()
        cursor.executescript(comando)
        conexao.commit()
    except sqlite3.Error as e:
        print(f'\nErro ao gravar a tabela: {e}')
    finally:
        conexao.close()

def editar_dados_db (nome_db,comando,parametros):
    try:
        conexao=sqlite3.connect(nome_db)
        cursor=conexao.cursor()
        cursor.execute(comando,parametros)
        conexao.commit()
        print('\nDados editados com sucesso!')
    except sqlite3.Error as e:
        print(f'Erro ao editar dados: {e}')
    finally:
        conexao.close()

def consultar_dados_db (nome_db,comando,parametros):
    try:
        conexao=sqlite3.connect(nome_db)
        cursor=conexao.cursor()
        cursor.execute(comando,parametros)
        valor=cursor.fetchall()
    except sqlite3.Error as e:
        print(f'Erro ao consultar dados: {e}')
        conexao.close()
    else:
        conexao.close()
        return valor