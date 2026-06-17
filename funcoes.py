import json
import glob
import os

def carregar_arquivo():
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
    
def salvar_arquivo(dados,nome_arquivo):
    with open(nome_arquivo,'w',encoding="utf-8") as arquivo:
        json.dump(dados,arquivo,indent=4,ensure_ascii=False)