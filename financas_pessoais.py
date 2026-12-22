import sqlite3

from funcoes import (
    consultar_dados_db,
    converter_texto,
    criar_db,
    editar_dados_db,
    perguntar,
    perguntar_mes,
    perguntar_opcao,
    perguntar_valor,
)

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


def formatar_valor(valor):
    # A primeira versão aceitava texto como valor; esses registros ainda podem existir.
    if isinstance(valor, (int, float)):
        return f'R${valor:.2f}'
    return f'valor inválido ({valor})'


def exibir_menu(*opcoes):
    print(60 * '=')
    for numero, opcao in enumerate(opcoes, start=1):
        print(f'{numero}) {opcao}')
    print(60 * '=')
    return perguntar_opcao('\nDigite a opção desejada: ', range(1, len(opcoes) + 1))


def escolher_lancamento(nome, banco, mes, acao):
    """Lista os lançamentos do mês e devolve o escolhido, ou None."""
    lancamentos = {linha[0]: linha for linha in consultar_dados_db(banco, comando_consultar_tabela, (mes,))}
    if not lancamentos:
        print(f'\nSem {nome} para {acao}')
        return None
    print()
    for id_, descricao, valor in lancamentos.values():
        print(f'id: {id_}; {descricao}: {formatar_valor(valor)}')
    escolhido = perguntar_opcao(
        f'\nDigite o id para {acao}, ou 0 para voltar: ',
        [0, *lancamentos],
        'Id inválido, tente novamente.',
    )
    return lancamentos.get(escolhido)


def menu_alteracao(nome, banco, mes):
    alterar_tabela(nome)
    opcao = exibir_menu(f'Adicionar {nome}', f'Alterar {nome}', f'Excluir {nome}', 'Voltar')
    if opcao == 1:
        descricao = perguntar('\nDigite a descrição: ', converter_texto, 'A descrição não pode ficar vazia.')
        valor = perguntar_valor('Digite o valor: ')
        editar_dados_db(banco, comando_inserir, (descricao, valor, mes))
    elif opcao == 2:
        lancamento = escolher_lancamento(nome, banco, mes, 'alterar')
        if lancamento:
            id_, descricao, valor = lancamento
            print('\nPressione Enter para manter o dado atual.')
            descricao = perguntar(f'Descrição ({descricao}): ', converter_texto, '', atual=descricao)
            valor = perguntar_valor(f'Valor ({formatar_valor(valor)}): ', atual=valor)
            novo_mes = perguntar_mes(f'Mês ({mes}): ', atual=mes)
            editar_dados_db(banco, comando_alterar, (descricao, valor, novo_mes, id_))
    elif opcao == 3:
        lancamento = escolher_lancamento(nome, banco, mes, 'excluir')
        if lancamento:
            editar_dados_db(banco, comando_remover, (lancamento[0],))


def consultar_mes(nome, banco, mes):
    alterar_tabela(nome)
    linhas = consultar_dados_db(banco, comando_consultar_tabela, (mes,))
    total = consultar_dados_db(banco, comando_contultar_total, (mes,))[0][0]
    return linhas, total or 0  # sem lançamentos, o SUM do SQL devolve None


def exibir_balanço_mes(banco, mes):
    rendimentos, rendimento_total = consultar_mes('rendimentos', banco, mes)
    despesas, gasto_total = consultar_mes('despesas', banco, mes)
    if not rendimentos and not despesas:
        print('\nSem informações no mês selecionado')
        return
    for titulo, linhas, total in (
        ('Rendimentos', rendimentos, rendimento_total),
        ('Gastos', despesas, gasto_total),
    ):
        print(f'\n{titulo}:\n')
        for _, descricao, valor in linhas:
            print(f'{descricao}: {formatar_valor(valor)}')
        print(f'\nTotal: {formatar_valor(total)}')
    print(f'\nBalanço final: {formatar_valor(rendimento_total - gasto_total)}')


def abrir_banco():
    while True:
        nome = input('Digite o nome do banco de dados a ser aberto: ').strip()
        if not nome:
            print('\nO nome não pode ficar vazio.')
            continue
        try:
            criar_db(f'{nome}.db', comando_criar)
        except sqlite3.Error as erro:
            print(f'\nNão foi possível abrir {nome}.db: {erro}')
        else:
            return f'{nome}.db'


def principal():
    banco = abrir_banco()
    mes = perguntar_mes('\nDigite o mês a ser consultado, no formato AAAA-MM: ')
    while True:
        print(f'\nMês selecionado: {mes}\n')
        opcao = exibir_menu(
            'Exibir balanço do mês',
            'Modificar rendimentos',
            'Modificar despesas',
            'Alterar mês',
            'Encerrar programa',
        )
        try:
            if opcao == 1:
                exibir_balanço_mes(banco, mes)
            elif opcao == 2:
                menu_alteracao('rendimentos', banco, mes)
            elif opcao == 3:
                menu_alteracao('despesas', banco, mes)
            elif opcao == 4:
                mes = perguntar_mes('\nDigite o novo mês, no formato AAAA-MM: ')
            else:
                break
        except sqlite3.Error as erro:
            print(f'\nErro no banco de dados: {erro}')


if __name__ == '__main__':
    try:
        principal()
    except (KeyboardInterrupt, EOFError):
        print('\nPrograma encerrado.')
