"""RAG: ler os PDFs, dividir em trechos, gerar embeddings e buscar no ChromaDB."""

import re
import time
from dataclasses import asdict, dataclass

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from agente_rag import config
from agente_rag.documentos import DOCUMENTOS, POR_NOME, Documento

# Linhas que só atrapalham a busca: o cabeçalho "S T Q Q S S D" e as linhas de números
# dos minicalendários mensais, e os rodapés repetidos do SEI.
_RUIDO = [
    re.compile(r"^\s*S\s+T\s+Q\s+Q\s+S\s+S\s+D\s*$"),
    re.compile(r"^\s*(\d{1,2}\s+){2,}\d{1,2}\s*$"),
    re.compile(r"^\s*\d{1,2}\s*$"),
    re.compile(r"SEI 23070\.\d+/\d+-\d+ / pg\. \d+"),
    re.compile(r"sei\.ufg\.br/sei/controlador\.php"),
    re.compile(r"^\s*\d{2}/\d{2}/\d{2}, \d{2}:\d{2} SEI/UFG"),
]


@dataclass
class Trecho:
    documento: str
    pagina: int
    texto: str
    url: str
    observacao: str = ""

    def citacao(self) -> str:
        return f"[{self.documento}, p. {self.pagina}]"

    def para_dict(self) -> dict:
        return asdict(self)


def limpar_texto(texto: str) -> str:
    linhas = [ln for ln in texto.splitlines() if not any(p.search(ln) for p in _RUIDO)]
    texto = "\n".join(ln.rstrip() for ln in linhas)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def carregar_paginas(doc: Documento) -> list[Document]:
    """Uma página do PDF vira um Document, já limpo e com metadados de fonte."""
    leitor = PdfReader(config.PASTA_PDFS / doc.arquivo)
    saida = []
    for numero, pag in enumerate(leitor.pages, start=1):
        texto = limpar_texto(pag.extract_text() or "")
        if not texto:
            continue
        saida.append(
            Document(
                page_content=texto,
                metadata={
                    "documento": doc.nome,
                    "titulo": doc.titulo,
                    "arquivo": doc.arquivo,
                    "url": doc.url,
                    "pagina": numero,
                },
            )
        )
    return saida


def dividir_em_trechos(paginas: list[Document]) -> list[Document]:
    """Divide página a página, para que cada trecho tenha uma única página de origem.

    Cada trecho ganha um cabeçalho com o título do documento. Sem ele, um trecho como
    "02/03 Início das aulas" do calendário de 2026 fica quase igual ao de 2027 e a busca
    não sabe de qual ano ele é.
    """
    divisor = RecursiveCharacterTextSplitter(
        chunk_size=config.TAMANHO_TRECHO,
        chunk_overlap=config.SOBREPOSICAO_TRECHO,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    trechos = divisor.split_documents(paginas)
    for t in trechos:
        t.page_content = f"{t.metadata['titulo']} — página {t.metadata['pagina']}\n{t.page_content}"
    return trechos


def embeddings() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(model=config.MODELO_EMBEDDING, output_dimensionality=768)


def abrir_banco() -> Chroma:
    return Chroma(
        collection_name=config.COLECAO,
        embedding_function=embeddings(),
        persist_directory=str(config.PASTA_CHROMA),
        collection_metadata={"hnsw:space": "cosine"},
    )


def indexar(documentos: list[Documento] = DOCUMENTOS, lote: int = 50) -> int:
    """Recria a coleção do zero e devolve quantos trechos foram indexados."""
    banco = abrir_banco()
    banco.reset_collection()
    paginas = [p for doc in documentos for p in carregar_paginas(doc)]
    trechos = dividir_em_trechos(paginas)
    ids = [f"{t.metadata['arquivo']}:p{t.metadata['pagina']}:{i}" for i, t in enumerate(trechos)]
    for i in range(0, len(trechos), lote):
        _com_espera(banco.add_documents, trechos[i : i + lote], ids=ids[i : i + lote])
        print(f"  {min(i + lote, len(trechos))}/{len(trechos)} trechos indexados")
    return len(trechos)


def _com_espera(funcao, *args, tentativas: int = 5, espera: int = 60, **kwargs):
    """O plano gratuito do Gemini aceita cerca de 100 embeddings por minuto. Ao bater no
    limite (erro 429), espera um minuto e tenta de novo."""
    for tentativa in range(tentativas):
        try:
            return funcao(*args, **kwargs)
        except Exception as erro:
            if "RESOURCE_EXHAUSTED" not in str(erro) or tentativa == tentativas - 1:
                raise
            print(f"  limite de requisições do Gemini; aguardando {espera}s...")
            time.sleep(espera)


class Buscador:
    """Busca semântica no ChromaDB. Fica separado para poder ser trocado nos testes."""

    def __init__(self, banco: Chroma | None = None):
        self.banco = banco or abrir_banco()

    def buscar(self, consulta: str, k: int = config.TRECHOS_POR_BUSCA, k_alteracao: int = 2) -> list[Trecho]:
        """Busca os k trechos mais próximos e, se algum vier de um documento alterado, busca
        também no documento que o altera.

        Sem isso, uma consulta como "quantos dias letivos 2026/2" trazia só o calendário
        original (101 dias) e deixava de fora a alteração que mudou o número (100 dias).
        """
        trechos = [_para_trecho(d) for d in self.banco.similarity_search(consulta, k=k)]
        presentes = {t.documento for t in trechos}
        for original in list(dict.fromkeys(t.documento for t in trechos)):
            for alteracao in POR_NOME[original].alterado_por if original in POR_NOME else ():
                if alteracao in presentes:
                    continue
                presentes.add(alteracao)
                extras = self.banco.similarity_search(
                    consulta, k=k_alteracao, filter={"documento": alteracao}
                )
                aviso = f"Este documento altera o {original}; onde os dois divergem, vale este."
                trechos += [_para_trecho(d, observacao=aviso) for d in extras]
        return trechos


def _para_trecho(d: Document, observacao: str = "") -> Trecho:
    return Trecho(
        documento=d.metadata["documento"],
        pagina=int(d.metadata["pagina"]),
        texto=d.page_content,
        url=d.metadata["url"],
        observacao=observacao,
    )
