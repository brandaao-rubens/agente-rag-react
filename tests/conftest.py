"""Dublês usados nos testes: nenhum teste chama o Gemini, o ChromaDB ou a BrasilAPI."""

import httpx
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agente_rag.rag import Trecho

FERIADOS_2026 = [
    {"date": "2026-09-07", "name": "Independência do Brasil", "type": "national"},
    {"date": "2026-10-12", "name": "Nossa Senhora Aparecida", "type": "national"},
    {"date": "2026-12-25", "name": "Natal", "type": "national"},
]


class BuscadorFalso:
    def __init__(self, trechos: list[Trecho]):
        self.trechos = trechos
        self.consultas: list[str] = []

    def buscar(self, consulta: str, k: int = 5) -> list[Trecho]:
        self.consultas.append(consulta)
        return self.trechos[:k]


class ModeloFalso(GenericFakeChatModel):
    """Devolve as mensagens roteirizadas em ordem e aceita bind_tools, como um LLM real."""

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture
def trechos() -> list[Trecho]:
    return [
        Trecho(
            "RGCG",
            24,
            "Art. 73. O trancamento não poderá ocorrer por mais de 4 semestres.",
            "http://x/rgcg.pdf",
        ),
        Trecho("RGCG", 25, "Art. 80. Trancamento compulsório.", "http://x/rgcg.pdf"),
    ]


@pytest.fixture
def buscador(trechos) -> BuscadorFalso:
    return BuscadorFalso(trechos)


@pytest.fixture
def cliente_http() -> httpx.Client:
    def responder(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/2026"):
            return httpx.Response(200, json=FERIADOS_2026)
        return httpx.Response(404, json={"message": "ano fora do intervalo"})

    return httpx.Client(transport=httpx.MockTransport(responder))


def roteiro(*mensagens: AIMessage) -> ModeloFalso:
    return ModeloFalso(messages=iter(mensagens))
