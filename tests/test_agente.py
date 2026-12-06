from langchain_core.messages import AIMessage

from agente_rag.agente import Agente, extrair_fontes
from tests.conftest import roteiro


def _trechos():
    return [
        {"documento": "RGCG", "pagina": 24, "texto": "a", "url": "u"},
        {"documento": "RGCG", "pagina": 25, "texto": "b", "url": "u"},
        {"documento": "Calendário 2026", "pagina": 2, "texto": "c", "url": "u"},
    ]


def test_fontes_vem_so_do_que_foi_citado_e_buscado():
    resposta = "Até 4 semestres [RGCG, p. 24]. Algo inventado [RGCG, p. 99]."
    fontes = extrair_fontes(resposta, _trechos())
    assert [(f["documento"], f["pagina"]) for f in fontes] == [("RGCG", 24)]
    assert fontes[0]["trecho"] == "a"


def test_citacao_com_varias_paginas():
    fontes = extrair_fontes("Ver [RGCG, p. 24, 25] e [Calendário 2026, p. 2].", _trechos())
    assert {(f["documento"], f["pagina"]) for f in fontes} == {
        ("RGCG", 24),
        ("RGCG", 25),
        ("Calendário 2026", 2),
    }


def test_varias_fontes_no_mesmo_colchete():
    # Caso real da avaliação: o modelo juntou duas fontes com ";" e a página 4 se perdia.
    fontes = extrair_fontes("De 10/08 a 12/12 [Calendário 2026, p. 2; RGCG, p. 25].", _trechos())
    assert {(f["documento"], f["pagina"]) for f in fontes} == {("Calendário 2026", 2), ("RGCG", 25)}


def test_resposta_sem_citacao_nao_tem_fontes():
    assert extrair_fontes("Não encontrei a informação.", _trechos()) == []


def test_laco_react_completo(buscador, cliente_http):
    modelo = roteiro(
        AIMessage(
            content="",
            tool_calls=[{"name": "buscar_documentos", "args": {"consulta": "trancamento"}, "id": "1"}],
        ),
        AIMessage(content="", tool_calls=[{"name": "feriados_nacionais", "args": {"ano": 2026}, "id": "2"}]),
        AIMessage(content="No máximo 4 semestres [RGCG, p. 24]."),
    )
    r = Agente(modelo=modelo, buscador=buscador, cliente_http=cliente_http).perguntar("Quantos trancamentos?")
    assert r.resposta == "No máximo 4 semestres [RGCG, p. 24]."
    assert r.ferramentas_usadas == ["buscar_documentos", "feriados_nacionais"]
    assert [(f["documento"], f["pagina"]) for f in r.fontes] == [("RGCG", 24)]
