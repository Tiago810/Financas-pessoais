from funcoes import criar_db,editar_dados_db,consultar_dados_db
from datetime import datetime

comando_criar=("""
    CREATE TABLE IF NOT EXISTS rendimentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        descricao TEXT,
        valor REAL,
        mes TEXT);
    CREATE TABLE IF NOT EXISTS despesas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        descricao TEXT,
        valor REAL,
        mes TEXT
    );
    """)

def alterar_tabela(nome_tabela):
    global comando_inserir,comando_alterar,comando_remover,comando_consultar_tabela,comando_contultar_total
    comando_inserir=(f"""
        INSERT INTO {nome_tabela} (descricao,valor,mes)
        VALUES (?,?,?)
        """)

    comando_alterar=(f"""
        UPDATE {nome_tabela} 
        SET descricao = ?, valor = ?, mes = ?
        WHERE id = ?
        """)

    comando_remover=(f"""
        DELETE FROM {nome_tabela}
        WHERE id = ?
        """)

    comando_consultar_tabela=(f"""
        SELECT id,descricao,valor FROM {nome_tabela}
        WHERE mes = ?
        """)

    comando_contultar_total=(f"""
        SELECT SUM(valor) FROM {nome_tabela}
        WHERE mes = ?
        """)
    
def menu_alteracao(nome):
    alterar_tabela(nome)
    print(60*'=')
    print(f'1) Adicionar {nome}'
        f'\n2) Alterar {nome} existente'
        f'\n3) Excluir {nome}'
        f'\n4) Voltar')
    print(f'{60*'='}')
    try:
        opção=int(input('\nDigite a opção desejada: '))
        while opção not in range(1,5):
            opção=input('\nOpção inválida, degite novamente: ')
    except ValueError:
        print('\nA opção digitada não é um número')
    if opção == 1:
        parametros=input(f'\nDigite o nome e o valor do {nome}, separados por vírgula: ').split(',')
        parametros.append(mes[0])
        editar_dados_db(banco,comando_inserir,parametros)
    elif opção == 2:
        valores=consultar_dados_db(banco,comando_consultar_tabela,mes)
        if len(valores) == 0:
            print(f'\nSem {nome} para alterar')
        else:
            ids=[]
            for item in valores:
                print(f'id: {item[0]}; {item[1]}: R${item[2]:.2f}')
                ids.append(item[0])
            id=int(input(f'\nDigite o id do {nome} a ser alterado: '))
            while id not in (ids):
                id=int(input('Id inválido, tente novamente: '))
            parametros=input('Digite o novo nome, valor e mês de referência (deixe o mes em branco para manter o atual) do rendimento, separados por vírgula: ').split(',')
            if len(parametros)==2 : parametros.append(mes[0])
            parametros.append(id)
            editar_dados_db(banco,comando_alterar,parametros)
    elif opção == 3:
        valores=consultar_dados_db(banco,comando_consultar_tabela,mes)
        if len(valores) == 0:
            print(f'\nSem {nome} para excluir')
        else:
            ids=[]
            for item in valores:
                print(f'id: {item[0]}; {item[1]}: R${item[2]:.2f}')
                ids.append(item[0])
            id=int(input(f'\nDigite o id do {nome} a ser excluido: '))
            while id not in ids:
                id=int(input('Id inválido, tente novamente: '))
            editar_dados_db(banco,comando_remover,(id,))

banco=input('Digite o nome do banco de dados a ser aberto: ')+'.db'
criar_db(banco,comando_criar)

mes=(input('\nDigite o mês a ser consultado, no formato AAAA-MM: '),)
while True:
    try:
        datetime.strptime(mes[0],"%Y-%m")
    except:
        mes=(input('\nMês inválido, digite um mês no formato AAAA-MM: '),)
    else : break

def exibir_balanço_mes(mes):
    alterar_tabela('rendimentos')
    rendimentos=consultar_dados_db(banco,comando_consultar_tabela,mes)
    rendimento_total=consultar_dados_db(banco,comando_contultar_total,mes)
    alterar_tabela('despesas')
    despesas=consultar_dados_db(banco,comando_consultar_tabela,mes)
    gasto_total=consultar_dados_db(banco,comando_contultar_total,mes)
    if len(rendimentos) == 0 or len(despesas) == 0:
        print('\nSem informações no mês selecionado')
    else:
        balanço=rendimento_total[0][0]-gasto_total[0][0]
        print(f'\nRendimentos:\n')
        for item in rendimentos:
            print(f'{item[1]}: R${item[2]:.2f}')
        print(f'\nTotal: R${rendimento_total[0][0]:.2f}')
        print(f'\nGastos:\n')
        for item in despesas:
            print(f'{item[1]}: R${item[2]:.2f}')
        print(f'\nTotal: R${gasto_total[0][0]:.2f}')
        print(f'\nBalanço final: R${balanço:.2f}')

while True:
    print(f'\nOpções:\n')
    print(60*'=')
    print(f'1) Exibir balanço do mês'
        f'\n2) Modificar rendimentos'
        f'\n3) Modificar despesas'
        f'\n4) Alterar mês'
        f'\n5) Encerrar programa')
    print(f'{60*'='}')
    try:
        opção=int(input('\nDigite a opção desejada: '))
        while opção not in range(1,6):
            opção=input('\nOpção inválida, degite novamente: ')
    except ValueError:
        print('\nA opção digitada não é um número')
    
    if opção == 1:
        exibir_balanço_mes(mes)
    elif opção == 2:
        nome='rendimentos'
        menu_alteracao(nome)
    elif opção == 3:
        nome='despesas'
        menu_alteracao(nome)
    elif opção == 4:
        mes=(input('\nDigite o novo mês, no formato AAAA-MM: '),)
        while True:
            try:
                datetime.strptime(mes[0],"%Y-%m")
            except:
                mes=(input('\nMês inválido, digite um mês no formato AAAA-MM: '),)
            else : break
    else : break