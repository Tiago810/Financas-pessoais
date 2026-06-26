from funcoes import criar_db,editar_dados_db,consultar_dados_db

comando_criar=("""
    CREATE TABLE IF NOT EXISTS rendas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        descricao TEXT,
        valor REAL,
        mes TEXT);
    CREATE TABLE IF NOT EXISTS contas (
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

banco=input('Digite o nome do banco de dados a ser aberto: ')+'.db'
criar_db(banco,comando_criar)

mes=(input('Digite o mês a ser consultado, no formato AAAA-MM: '),)

def exibir_balanço_mes(mes):
    alterar_tabela('rendas')
    rendimentos=consultar_dados_db(banco,comando_consultar_tabela,mes)
    rendimento_total=consultar_dados_db(banco,comando_contultar_total,mes)
    alterar_tabela('contas')
    contas=consultar_dados_db(banco,comando_consultar_tabela,mes)
    gasto_total=consultar_dados_db(banco,comando_contultar_total,mes)
    balanço=rendimento_total[0][0]-gasto_total[0][0]
    print(f'\nRendimentos:\n')
    for item in rendimentos:
        print(f'{item[1]}: R${item[2]:.2f}')
    print(f'\nTotal: R${rendimento_total[0][0]:.2f}')
    print(f'\nGastos:\n')
    for item in contas:
        print(f'{item[1]}: R${item[2]:.2f}')
    print(f'\nTotal: R${gasto_total[0][0]:.2f}')
    print(f'\nBalanço final: R${balanço:.2f}')

while True:
    print(f'\nOpções:\n')
    print(60*'=')
    print(f'1) Exibir balanço do mês'
        f'\n2) Adicionar rendimento'
        f'\n3) Alterar rendimento'
        f'\n4) Remover rendimento'
        f'\n5) Adicionar despesa'
        f'\n6) Alterar despesa'
        f'\n7) Remover despesa'
        f'\n8) Encerrar programa')
    print(f'{60*'='}')
    opção=input('\nDigite a opção desejada: ')
    while opção not in ('1','2','3','4','5','6','7','8'):
        opção=input('\nOpção inválida, degite novamente: ')
    if opção in ('2','3','4'):
        alterar_tabela('rendas')
    elif opção in ('5','6','7'):
        alterar_tabela('contas')
    if opção == '1':
        exibir_balanço_mes(mes)
    elif opção == '2':
        parametros=input(f'\nDigite o nome e o valor do rendimento, separados por vírgula: ').split(',')
        parametros.append(mes[0])
        editar_dados_db(banco,comando_inserir,parametros)
    elif opção == '3':
        rendimentos=consultar_dados_db(banco,comando_consultar_tabela,mes)
        for item in rendimentos:
            print(f'id: {item[0]}; {item[1]}: R${item[2]:.2f}')
        id=int(input('Digite o id do rendimento a ser alterado: '))
        parametros=input('Digite a nova descrição, valor e mês de referência (deixe o mes em branco para manter o atual) do rendimento, separador por vírgula: ').split(',')
        if len(parametros)==2 : parametros.append(mes[0])
        parametros.append(id)
        editar_dados_db(banco,comando_alterar,parametros)
    elif opção == '4':
        rendimentos=consultar_dados_db(banco,comando_consultar_tabela,mes)
        for item in rendimentos:
            print(f'id: {item[0]}; {item[1]}: R${item[2]:.2f}')
        id=int(input('Digite o id do rendimento a ser excluido: '))
        editar_dados_db(banco,comando_remover,(id,))
    elif opção == '5':
        parametros=input(f'\nDigite o nome e o valor da despesa, separados por vírgula: ').split(',')
        parametros.append(mes[0])
        editar_dados_db(banco,comando_inserir,parametros)
    elif opção == '6':
        despesas=consultar_dados_db(banco,comando_consultar_tabela,mes)
        for item in despesas:
            print(f'id: {item[0]}; {item[1]}: R${item[2]:.2f}')
        id=int(input('Digite o id da despesa a ser alterada: '))
        parametros=input('Digite a nova descrição, valor e mês de referência (deixe o mes em branco para manter o atual) da despesa, separados por vírgula: ').split(',')
        if len(parametros)==2 : parametros.append(mes[0])
        parametros.append(id)
        editar_dados_db(banco,comando_alterar,parametros)
    elif opção == '7':
        despesas=consultar_dados_db(banco,comando_consultar_tabela,mes)
        for item in despesas:
            print(f'id: {item[0]}; {item[1]}: R${item[2]:.2f}')
        id=int(input('Digite o id da despesa a ser excluida: '))
        editar_dados_db(banco,comando_remover,(id,))
    else : break