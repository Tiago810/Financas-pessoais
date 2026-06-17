from funcoes import salvar_arquivo,carregar_arquivo

carregar=carregar_arquivo()
if carregar==0 : dados,nome_arquivo=[0,{},{}],''
else : dados,nome_arquivo=carregar[0],carregar[1]
saldo_inicial=0
rendas=dados[1]
contas=dados[2]

def calcular_saldo(saldo=saldo_inicial,rendas=rendas,contas=contas):
    for chave in rendas.keys() : saldo=saldo+rendas[chave]
    for chave in contas.keys() : saldo=saldo-contas[chave]
    return saldo

def alterar_renda(referência,valor):
    rendas[referência]=valor

def alterar_contas(referência,valor):
    contas[referência]=valor

def remover_renda(referência):
    del rendas[referência]

def remover_conta(referência):
    del contas[referência]

def exibir_balanço_completo(saldo,rendas,contas):
    print(f'\n{60*'='}\n')
    print(f'Rendimentos do mês\n')
    for chave in rendas.keys() : print(f'{chave}: R${rendas[chave]:.2f}')
    print(f'\n{60*'='}\n')
    print(f'Gastos do mês\n')
    for chave in contas.keys() : print(f'{chave}: R${contas[chave]:.2f}')
    print(f'\n{60*'='}')
    print(f'\nSaldo atual: R${saldo:.2f}')

while True:
    saldo_final=calcular_saldo()

    print(f'\nOpções:\n')
    print(60*'=')
    print(f'1) Exibir balanço atual'
        f'\n2) Adicionar ou alterar rendimento'
        f'\n3) Adicionar ou alterar despesa'
        f'\n4) Remover rendimento'
        f'\n5) Remover despesa'
        f'\n6) Sair do programa')
    print(f'{60*'='}')
    opção=input('\nDigite a opção desejada: ')
    while opção not in ('1','2','3','4','5','6'):
        opção=input('\nOpção inválida, degite novamente: ')
    if opção == '1':
        exibir_balanço_completo(saldo_final,rendas,contas)
    elif opção == '2':
        referência=input('\nDigite o nome do rendimento a ser adicionado/alterado: ')
        valor=float(input('\nDigite o valor do rendimento: '))
        alterar_renda(referência,valor)
        saldo_final=calcular_saldo()
    elif opção == '3':
        referência=input('\nDigite o nome da despesa a ser adicionada/alterada: ')
        valor=float(input('\nDigite o valor da despesa: '))
        alterar_contas(referência,valor)
        saldo_final=calcular_saldo()
    elif opção == '4':
        referência=input('\nDigite o nome do rendimento a ser removido: ')
        redimentos=[chave for chave in rendas.keys()]
        if referência not in redimentos:
            print('\nRendimento não encontrado.')
        else:
            remover_renda(referência)
    elif opção == '5':
        referência=input('\nDigite o nome da despesa a ser removida: ')
        despesas=[chave for chave in contas.keys()]
        if referência not in despesas:
            print('\nDespesa não encontrada.')
        else:
            remover_conta(referência)
    elif opção == '6':
        break

dados=[saldo_final,rendas,contas]
if nome_arquivo == '':
    nome_arquivo=input('\nDigite o mês referente ao novo arquivo, no formato aaaa-mm, ou deixe em branco para descartar o banco de dados: ')+'.json'
    if nome_arquivo == '.json' : exit()
else:
    novo_nome=input('\nDigite um novo mês no formato aaaa-mm, deixe em branco para sobrescrever o arquivo atual, ou digite "N" para descartar as alterações: ')
    if novo_nome == 'N' : exit()
    if novo_nome != '' : nome_arquivo=novo_nome+'.json'
salvar_arquivo(dados,nome_arquivo)