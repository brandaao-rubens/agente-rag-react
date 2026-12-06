"""API HTTP: POST /perguntar devolve a resposta do agente e as fontes."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from agente_rag.agente import Agente


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=3, max_length=1000, examples=["Quantos semestres posso trancar?"])


class Fonte(BaseModel):
    documento: str
    pagina: int
    url: str
    trecho: str


class RespostaAPI(BaseModel):
    resposta: str
    fontes: list[Fonte]
    ferramentas_usadas: list[str]


app = FastAPI(
    title="Agente RAG ReAct – UFG",
    description="Responde dúvidas sobre o regulamento da graduação e o calendário acadêmico da UFG.",
    version="1.0.0",
)


@lru_cache
def obter_agente() -> Agente:
    return Agente()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/perguntar", response_model=RespostaAPI)
def perguntar(corpo: Pergunta, agente: Annotated[Agente, Depends(obter_agente)]) -> RespostaAPI:
    try:
        r = agente.perguntar(corpo.pergunta)
    except Exception as erro:  # erro do Gemini, da BrasilAPI ou do banco
        raise HTTPException(status_code=502, detail=f"Falha ao gerar a resposta: {erro}") from erro
    return RespostaAPI(resposta=r.resposta, fontes=r.fontes, ferramentas_usadas=r.ferramentas_usadas)
