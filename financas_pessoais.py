from sqlalchemy import create_engine,text
from datetime import datetime
import pandas as pd
import glob
import time

def criar_banco():
    banco=input('\nDigite o nome do novo banco de dados, ou "x" para encerrar o programa: ')
    if banco == 'x':
        print('Encerrando programa.')
        time.sleep(1.5)
        exit()
    else:
        print()
        engine=create_engine(f'sqlite:///{banco}.db')
        with engine.connect() as conexao:
            comando=("""
                CREATE TABLE IF NOT EXISTS rendimentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    descricao TEXT,
                    valor REAL,
                    mes TEXT);
                """)
            conexao.execute(text(comando))
            comando=("""
                CREATE TABLE IF NOT EXISTS despesas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    descricao TEXT,
                    valor REAL,
                    mes TEXT
                );
                """)
            conexao.execute(text(comando))
            rendimentos=pd.read_sql_table('rendimentos',con=engine)
            despesas=pd.read_sql_table('despesas',con=engine)
            conexao.commit()
            return rendimentos,despesas,banco

def selecionar_mes(meses):
    while True:
        print('\nMeses existentes no banco de dados: ')
        print('\n0) Adicionar novo mês')
        for indice,item in enumerate(meses):
            print(f'{indice+1}) {item}')
        opcao=input('\nSelecione um mês, ou digite "x" para encerrar o programa: ')
        if opcao == 'x':
            print('\nEncerrando o programa.')
            time.sleep(1.5)
            exit()
        elif opcao == '0':
            mes=input('\nDigite o novo mês, no formato AAAA-MM: ')
            break
        else:
            try:
                opcao=int(opcao)-1
                if opcao not in range(len(meses)):
                    raise ValueError
            except ValueError:
                print('\nopcao inválida.')
            else:
                mes=meses[opcao]
                break
    while True:
        try:
            datetime.strptime(mes,"%Y-%m")
        except:
            mes=input('\nMês inválido, digite um mês no formato AAAA-MM: ')
        else : return mes

def exibir_balanço_mes(rendas,despesas,mes):
    comando=f'mes == "{mes}"'
    despesas_mes=despesas.query(comando)
    rendimentos_mes=rendas.query(comando)
    if len(despesas_mes) == 0 and len(rendimentos_mes) == 0:
        print('\nSem informações no mês selecionado')
    else:
        if len(rendimentos_mes) == 0:
            rendimento_total = 0
        else:
            rendimento_total=rendimentos_mes['valor'].sum()
        if len(despesas_mes) == 0:
            despesa_total = 0
        else:
            despesa_total=despesas_mes['valor'].sum()
        balanço=rendimento_total-despesa_total
        print(f'\nRendimentos:\n')
        if len(rendimentos_mes) != 0 : print(rendimentos_mes.to_string(index=False))
        else : print('************************************')
        print(f'\nTotal: R${rendimento_total:.2f}')
        print(f'\nDespesas:\n')
        if len(despesas_mes) != 0 : print(despesas_mes.to_string(index=False))
        else : print('************************************')
        print(f'\nTotal: R${despesa_total:.2f}')
        print(f'\nBalanço final: R${balanço:.2f}')

def menu_alteracao(nome:str,tabela:pd.DataFrame,mes):
    ids=tabela.loc[tabela['mes']==mes,'id'].tolist()
    while True:
        print(f'\n{60*'='}')
        print(f'1) Adicionar {nome}'
            f'\n2) Alterar {nome} existente'
            f'\n3) Excluir {nome}'
            f'\n4) Voltar')
        print(f'{60*'='}')
        try:
            opcao=int(input('\nDigite a opção desejada: '))
            if opcao not in range(1,5):
                raise ValueError
        except ValueError:
            print('\nPpção inválida')
        else : break
    if opcao == 1:
        if tabela.empty : novo_id=1
        else : novo_id=tabela['id'].max()+1
        descricao=input(f'\nDigite a descrição do(a) {nome}: ')
        while True:
            valor=input(f'Digite o valor do(a) {descricao}: ')
            try:
                valor=float(valor)
            except ValueError:
                print('Valor inválido.')
            else:
                break
        tabela=pd.concat([tabela,pd.DataFrame({"id":[novo_id], "descricao":[descricao], "valor":[valor], "mes":[mes]})],ignore_index=True)
    elif opcao == 2:
        if len(ids) == 0:
            print(f'\nSem {nome} para alterar')
        else:
            print('\n'+tabela[tabela['mes']==mes].to_string(index=False))
            while True:
                id=input(f'\nDigite o id do(a) {nome} a ser alterado(a): ')
                try:
                    id=int(id)
                    if id not in ids:
                        raise ValueError
                except ValueError:
                    print('\nOpção inválida.')
                else : break
            while True:
                descricao=input(f'\nDigite a nova descrição do(a) {nome}: ')
                valor=input(f'Digite o valor do(a) {descricao}: ')
                while True:
                    try:
                        valor=int(valor)
                    except ValueError:
                        print('Valor inválido: ')
                    else:
                        break
                break
            tabela.loc[tabela['id']==id,'descricao']=descricao
            tabela.loc[tabela['id']==id,'valor']=valor
            tabela.loc[tabela['id']==id,'mes']=mes
                
    elif opcao == 3:
        if len(ids) == 0:
            print(f'\nSem {nome} para excluir')
        else:
            print('\n'+tabela[tabela['mes']==mes].to_string(index=False))
            while True:
                id=input(f'\nDigite o id do(a) {nome} a ser excluido(a): ')
                try:
                    id=int(id)
                    if id not in ids:
                        raise ValueError
                except ValueError:
                    print('\nOpção inválida.')
                else:
                    tabela.drop(tabela[tabela['id']==id].index,inplace=True)
                    break
    return tabela

arquivos=glob.glob(f'*.db')
if len(arquivos) == 0:
    while True:
        opcao=input('Nenhum banco de dados detectado, deseja criar um novo(S/N)? ')
        if opcao.lower() == 's':
            rendimentos,despesas,banco=criar_banco()
            mes=input('\nDigite o mês inicial, no formato AAAA-MM: ')
            break
        elif opcao.lower() == 'n':
            print('\nEncerrando programa.')
            time.sleep(1.5)
            exit()
        else:
            print('\nOpção inválida.\n')
else:
    while True:
        print('\nBancos disponíveis:')
        print('\n0) Criar novo banco')
        for indice,arquivo in enumerate(arquivos):
            print(f'{indice+1}) {arquivo}')
        opcao=input('\nDigite o número do banco a ser carregado ou "x" para encerrar o programa: ')
        if opcao == 'x':
            print('\nEncerrando o programa.')
            time.sleep(1.5)
            exit()
        elif opcao == '0':
            rendimentos,despesas,banco=criar_banco()
            mes=input('\nDigite o mês inicial, no formato AAAA-MM: ')
            break
        try:
            opcao=int(opcao)-1
            if opcao not in range(len(arquivos)):
                raise ValueError
        except ValueError:
            print('\nOpção inválida.')
            continue
        else:
            engine=create_engine(f'sqlite:///{arquivos[opcao]}')
            rendimentos=pd.read_sql_table('rendimentos',con=engine)
            despesas=pd.read_sql_table('despesas',con=engine)
            meses=sorted(list(set(rendimentos['mes']).union(set(despesas['mes']))))
            mes=selecionar_mes(meses)
            banco=arquivos[opcao]
            break

while True:
    while True:
        print(f'\nOpções:\n')
        print(60*'=')
        print(f'1) Exibir balanço do mês'
            f'\n2) Modificar rendimentos'
            f'\n3) Modificar despesas'
            f'\n4) Alterar mês'
            f'\n5) Salvar alterações'
            f'\n6) Encerrar programa')
        print(f'{60*'='}')
        try:
            opcao=int(input('\nDigite a opção desejada: '))
            while opcao not in range(1,7):
                raise ValueError
            break
        except ValueError:
            print('\nOpção inválida.')

    if opcao == 1:
        exibir_balanço_mes(rendimentos,despesas,mes)
    elif opcao == 2:
        rendimentos=menu_alteracao('rendimentos',rendimentos,mes)
    elif opcao == 3:
        despesas=menu_alteracao('despesas',despesas,mes)
    elif opcao == 4:
        mes=selecionar_mes(meses)
    elif opcao == 5:
        engine=create_engine(f'sqlite:///{banco}')
        with engine.connect() as conexao:
            comando=("""
                DELETE FROM rendimentos
            """)
            conexao.execute(text(comando))
            comando=("""
                DELETE FROM despesas
            """)
            conexao.execute(text(comando))
            conexao.commit()
        rendimentos.to_sql(
            name='rendimentos',
            con=engine,
            if_exists='append',
            index=False
        )
        despesas.to_sql(
            name='despesas',
            con=engine,
            if_exists='append',
            index=False
        )
        print('Dados salvos com suvesso')
        time.sleep(1.5)
    else : break

print('\nEncerrando o programa.')
time.sleep(1.5)