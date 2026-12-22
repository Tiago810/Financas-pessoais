"""Faturas fictícias em PDF, com o texto nas mesmas posições das reais.

Para gerar de novo os arquivos de `exemplos/`: uv run python tests/faturas.py
"""

from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"

# Cada página é uma lista de linhas; cada linha, uma lista de (posição x, texto).
BB = [
    [
        [(24, "Ourocard Banco do Brasil")],
        [(24, "Vencimento"), (200, "Total da fatura")],
        [(24, "24/11/2026"), (200, "R$ 268,96")],
    ],
    [
        [(50, "Lançamentos nesta fatura")],
        [(157, "Fatura fechada em 12/11/2026")],
        [(48, "Data"), (82, "Descrição"), (446, "País"), (508, "Valor")],
        [(82, "SALDO FATURA ANTERIOR"), (446, "BR"), (508, "R$ 100,00")],
        [(48, "26/10"), (82, "PGTO. QR CODE PIX 4700"), (446, "BR"), (504, "R$ -100,00")],
        [(48, "11/11"), (82, "DESC DIFERENC ANUI. TIT-PARC 08/12"), (446, "BR"), (504, "R$ -18,00")],
        [(82, "Restaurantes")],
        [(48, "16/10"), (82, "LANCHE EXEMPLO"), (180, "FLORIANOPOLIS"), (446, "BR"), (518, "R$ 19,00")],
        [(82, "Outros lançamentos")],
        [(48, "20/10"), (82, "PIX - FULANO DE TAL"), (446, "BR"), (518, "R$ 50,00")],
        [(48, "11/11"), (82, "ANUIDADE DIFERENCIADA TIT-PARC 08/12"), (446, "BR"), (518, "R$ 18,00")],
        [(82, "Compras parceladas")],
        [(48, "20/08"), (82, "LOJA EXEMPLO PARC 03/03 FLORIANOPOL"), (446, "BR"), (518, "R$ 99,98")],
        [(48, "15/12"), (82, "MOVEIS EXEMPLO PARC 11/12 SAO JOSE"), (446, "BR"), (518, "R$ 109,98")],
        [(48, "03/11"), (82, "LOJA EXEMPLO ESTORNO"), (446, "BR"), (518, "R$ -10,00")],
        [(48, "Total da Fatura"), (496, "R$ 268,96")],
    ],
]
MP = [
    [
        [(40, "Emitida em: 29/11/2026")],
        [(40, "Total a pagar"), (185, "Vence em"), (300, "Limite total"), (420, "Saque total")],
        [(40, "R$ 245,50"), (185, "04/12/2026"), (300, "R$ 1.000,00"), (420, "R$ 50,00")],
        # O resumo tem duas colunas, que viram uma linha só no texto.
        [(40, "Consumos de 30/10 a 29/11"), (200, "R$ 130,00"), (300, "Juros do mês anterior"), (500, "R$ 12,50")],
        [(40, "Tarifas e encargos"), (200, "R$ 3,00"), (300, "Pagamentos e créditos devolvidos"), (500, "R$ 52,00")],
        [(40, "Multas por atraso"), (200, "R$ 2,00")],
        [(300, "Total da fatura de novembro"), (500, "R$ 150,00")],
        [(40, "Total"), (200, "R$ 245,50")],
        [(40, "Pague pelo app do Mercado Pago")],
        [(40, "Vencimento: 04/12/2026")],
    ],
    [
        [(32, "Detalhes de consumo")],
        [(42, "Movimentações na fatura")],
        [(42, "Data"), (94, "Movimentações"), (480, "Valor em R$")],
        [(42, "03/11"), (94, "Ajuste de valor cobrado"), (502, "R$ 1,00")],
        [(42, "03/11"), (94, "Ajuste de valor cobrado"), (502, "R$ 1,00")],
        [(42, "03/11"), (94, "Pagamento da fatura de novembro/2026"), (502, "R$ 50,00")],
        [(42, "04/11"), (94, "IOF do rotativo"), (502, "R$ 1,00")],
        [(42, "04/11"), (94, "Juros de mora"), (502, "R$ 2,00")],
        [(42, "04/11"), (94, "Multa por atraso"), (502, "R$ 2,00")],
        [(42, "04/11"), (94, "Juros do rotativo"), (502, "R$ 12,50")],
        [(42, "Cartão Visa [************1234]")],
        [(42, "Data"), (94, "Movimentações"), (480, "Valor em R$")],
        [(42, "02/11"), (94, "LOJA*EXEMPLO"), (512, "R$ 40,00")],
        [(42, "09/10"), (94, "CELULAR EXEMPLO"), (390, "Parcela 14 de 18"), (513, "R$ 30,00")],
        [(42, "28/11"), (94, "Estorno LOJA*EXEMPLO"), (515, "R$ 5,00")],
        [(40, "Total"), (500, "R$ 65,00")],
    ],
    [
        [(40, "Vencimento: 04/12/2026")],
        [(42, "Cartão Visa [************5678]")],
        [(42, "Data"), (94, "Movimentações"), (480, "Valor em R$")],
        [(42, "27/11"), (94, "CURSO EXEMPLO"), (396, "Parcela 1 de 12"), (515, "R$ 30,00")],
        [(40, "Total"), (500, "R$ 30,00")],
        [(42, "Outras movimentações")],
        [(42, "Data"), (94, "Movimentações"), (480, "Valor em R$")],
        [(42, "27/11"), (94, "SERVICO EXEMPLO"), (515, "R$ 35,00")],
        [(40, "Total"), (500, "R$ 35,00")],
    ],
    [
        [(40, "Fechamento da fatura"), (229, "29/11/2026")],
        [(40, "Próximo fechamento"), (229, "29/12/2026")],
        [(40, "Lançamentos futuros")],
        [(42, "05/12"), (94, "NAO DEVE ENTRAR"), (512, "R$ 999,00")],
        [(40, "Compras parceladas R$ 1.000,00")],
        [(40, "Total R$ 1.000,00")],
    ],
]
MP_BOLETO = [
    [
        [(40, "Linha Digitável")],
        [(40, "Mercado Pago Instituição de Pagamento")],
        [(40, "Vencimento"), (300, "04/12/2026"), (400, "95,00")],
        [(40, "Ficha de Compensação")],
    ],
]


def gerar(caminho: Path, paginas: list, senha: str | None = None) -> Path:
    pdf = Canvas(str(caminho), pagesize=(595, 842), encrypt=senha, invariant=1)
    for linhas in paginas:
        pdf.setFont("Helvetica", 8)
        for numero, linha in enumerate(linhas):
            for x, texto in linha:
                pdf.drawString(x, 800 - 16 * numero, texto)
        pdf.showPage()
    pdf.save()
    return caminho


def trocar(paginas: list, antes: str, depois: str) -> list:
    assert any(antes in texto for linhas in paginas for linha in linhas for _, texto in linha)
    return [[[(x, texto.replace(antes, depois)) for x, texto in linha] for linha in linhas] for linhas in paginas]


if __name__ == "__main__":
    gerar(EXEMPLOS / "bb_cartao.pdf", BB)
    gerar(EXEMPLOS / "mp_cartao.pdf", MP)
