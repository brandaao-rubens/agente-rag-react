import pytest
from fastapi.testclient import TestClient

from agente_rag.agente import Resposta
from agente_rag.api import app, obter_agente


class AgenteFalso:
    def __init__(self, falhar: bool = False):
        self.falhar = falhar

    def perguntar(self, pergunta: str) -> Resposta:
        if self.falhar:
            raise RuntimeError("cota esgotada")
        return Resposta(
            resposta="No máximo 4 semestres [RGCG, p. 24].",
            fontes=[{"documento": "RGCG", "pagina": 24, "url": "u", "trecho": "Art. 73..."}],
            ferramentas_usadas=["buscar_documentos"],
        )


@pytest.fixture
def cliente():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_perguntar_devolve_resposta_e_fontes(cliente):
    app.dependency_overrides[obter_agente] = AgenteFalso
    resp = cliente.post("/perguntar", json={"pergunta": "Quantos semestres posso trancar?"})
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["resposta"].startswith("No máximo 4")
    assert corpo["fontes"][0] == {"documento": "RGCG", "pagina": 24, "url": "u", "trecho": "Art. 73..."}
    assert corpo["ferramentas_usadas"] == ["buscar_documentos"]


def test_pergunta_vazia_e_rejeitada(cliente):
    app.dependency_overrides[obter_agente] = AgenteFalso
    assert cliente.post("/perguntar", json={"pergunta": ""}).status_code == 422


def test_falha_do_agente_vira_502(cliente):
    app.dependency_overrides[obter_agente] = lambda: AgenteFalso(falhar=True)
    resp = cliente.post("/perguntar", json={"pergunta": "Quantos semestres posso trancar?"})
    assert resp.status_code == 502


def test_health(cliente):
    assert cliente.get("/health").json() == {"status": "ok"}
