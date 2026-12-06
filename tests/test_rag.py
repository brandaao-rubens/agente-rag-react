from langchain_core.documents import Document

from agente_rag import config
from agente_rag.rag import Buscador, dividir_em_trechos, limpar_texto


def test_limpar_texto_remove_minicalendario_e_rodape():
    bruto = (
        "MARÇO/2026\n"
        "S T Q Q S S D\n"
        "23 24 25 26 27 28 1\n"
        "2 3 4 5 6 7 8\n"
        "02/03 Período de aulas: Início das aulas de 2026/1.\n"
        "Anexo à Resolução (5798611)         SEI 23070.020828/2025-12 / pg. 10\n"
    )
    limpo = limpar_texto(bruto)
    assert "S T Q Q" not in limpo
    assert "23 24 25" not in limpo
    assert "SEI 23070" not in limpo
    assert "02/03 Período de aulas" in limpo


def test_trechos_mantem_pagina_e_ganham_cabecalho():
    paginas = [
        Document(
            page_content="Art. 1º " + "texto do regulamento. " * 200,
            metadata={
                "documento": "RGCG",
                "titulo": "Regulamento Geral",
                "arquivo": "a.pdf",
                "url": "u",
                "pagina": 7,
            },
        )
    ]
    trechos = dividir_em_trechos(paginas)
    assert len(trechos) > 1
    for t in trechos:
        assert t.metadata["pagina"] == 7
        assert t.page_content.startswith("Regulamento Geral — página 7\n")
        cabecalho = len("Regulamento Geral — página 7\n")
        assert len(t.page_content) - cabecalho <= config.TAMANHO_TRECHO


class BancoFalso:
    """Imita o Chroma: devolve resultados fixos e respeita o filtro por documento."""

    def __init__(self, docs):
        self.docs = docs
        self.filtros = []

    def similarity_search(self, consulta, k=5, filter=None):
        self.filtros.append(filter)
        docs = [d for d in self.docs if not filter or d.metadata["documento"] == filter["documento"]]
        return docs[:k]


def _doc(documento, pagina):
    return Document(
        page_content=f"{documento} p{pagina}", metadata={"documento": documento, "pagina": pagina, "url": "u"}
    )


def test_busca_traz_a_alteracao_quando_vem_trecho_do_original():
    banco = BancoFalso([_doc("Calendário 2026", 4), _doc("RGCG", 1), _doc("Alteração do Calendário 2026", 3)])
    trechos = Buscador(banco).buscar("dias letivos 2026/2", k=2)
    assert [(t.documento, t.pagina) for t in trechos] == [
        ("Calendário 2026", 4),
        ("RGCG", 1),
        ("Alteração do Calendário 2026", 3),
    ]
    assert "vale este" in trechos[-1].observacao
    assert banco.filtros == [None, {"documento": "Alteração do Calendário 2026"}]


def test_busca_nao_repete_alteracao_que_ja_veio():
    banco = BancoFalso([_doc("Calendário 2026", 4), _doc("Alteração do Calendário 2026", 3)])
    trechos = Buscador(banco).buscar("x", k=2)
    assert len(trechos) == 2
    assert banco.filtros == [None]


def test_documento_sem_alteracao_faz_uma_busca_so():
    banco = BancoFalso([_doc("RGCG", 24)])
    Buscador(banco).buscar("trancamento")
    assert banco.filtros == [None]
