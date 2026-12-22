"""Transforma CSV ou PDF em texto. O resto do app não precisa saber qual era."""

from collections.abc import Callable
from pathlib import Path

from financas.importadores.base import ErroDeLeitura

PedirSenha = Callable[[str], str]


def ler_texto(caminho: Path, pedir_senha: PedirSenha | None = None) -> tuple[str, str]:
    """Devolve (texto, formato)."""
    conteudo = caminho.read_bytes()
    if conteudo.startswith(b"%PDF"):
        return _ler_pdf(caminho, pedir_senha), "PDF"
    # O Banco do Brasil usa Windows-1252; o Mercado Pago, UTF-8.
    for codificacao, nome in (("utf-8-sig", "CSV em UTF-8"), ("cp1252", "CSV em Windows-1252")):
        try:
            return conteudo.decode(codificacao), nome
        except UnicodeDecodeError:
            continue
    raise ErroDeLeitura("formato não reconhecido: o arquivo não parece ser texto nem PDF")


def _ler_pdf(caminho: Path, pedir_senha: PedirSenha | None) -> str:
    # Importados só aqui porque são pesados: sem PDF, o app abre bem mais rápido.
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    senha = ""
    while True:
        try:
            with pdfplumber.open(caminho, password=senha) as pdf:
                texto = "\n".join(pagina.extract_text() for pagina in pdf.pages)
            break
        except PdfminerException as erro:
            if not (erro.args and isinstance(erro.args[0], PDFPasswordIncorrect)):
                raise ErroDeLeitura(f"não foi possível abrir o PDF: {erro}") from erro
            # A senha só existe nesta variável: nunca é gravada nem mostrada.
            mensagem = "Senha incorreta. Tente de novo" if senha else "O PDF tem senha. Digite"
            senha = pedir_senha(f"{mensagem} (Enter desiste): ") if pedir_senha else ""
            if not senha:
                raise ErroDeLeitura("o PDF está protegido por senha") from erro
    if not texto.strip():
        raise ErroDeLeitura("o PDF não tem texto, só imagem; baixe a fatura pelo app ou site do banco")
    return texto
