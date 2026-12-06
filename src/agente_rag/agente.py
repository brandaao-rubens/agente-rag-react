"""Agente ReAct: o LLM decide, a cada passo, se busca nos documentos, consulta os feriados
ou já responde. Usa o create_agent do LangChain 1.x, sucessor do create_react_agent do
LangGraph (que foi marcado como obsoleto no LangGraph 1.0)."""

import re
from dataclasses import dataclass, field
from datetime import date

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from agente_rag import config
from agente_rag.ferramentas import criar_ferramentas
from agente_rag.rag import Buscador

PROMPT_SISTEMA = """Você é um assistente que responde dúvidas de estudantes da Universidade \
Federal de Goiás (UFG) sobre regras da graduação e o calendário acadêmico. Hoje é {hoje}.

Regras:
1. Para qualquer regra ou data da UFG, use a ferramenta buscar_documentos. Nunca responda de memória.
2. Para feriados nacionais, use a ferramenta feriados_nacionais. Se a pergunta cruza feriados \
com o calendário (por exemplo, feriados dentro de um semestre), primeiro descubra as datas do \
período nos documentos e depois consulte os feriados desse intervalo.
3. Cite cada informação tirada dos documentos no formato exato [Documento, p. N], copiando o \
documento e a página que aparecem em "Fonte:" no trecho. Exemplo: [RGCG, p. 24]. Uma \
página por colchete. Para dados da ferramenta feriados_nacionais, escreva (BrasilAPI), sem colchetes.
4. Se uma alteração do calendário mudar uma data ou número, use a versão alterada e diga isso.
5. Se os documentos não trouxerem a resposta, diga que não encontrou a informação nos \
documentos. Não invente nem acrescente informações que não estejam nos trechos ou na BrasilAPI.
6. Responda em português, de forma curta e direta."""

# O formato pedido é [RGCG, p. 24], mas o modelo às vezes junta citações:
# [Calendário 2026, p. 2, 16], [RGCG, pp. 25 e 27] ou [Calendário 2026, p. 4; RGCG, p. 24].
_COLCHETES = re.compile(r"\[([^\[\]]+)\]")
_CITACAO = re.compile(r"^\s*(.+?),\s*p{1,2}(?:ág)?\.?\s*(\d+(?:\s*(?:,|e)\s*\d+)*)\s*$")


def citacoes(resposta: str) -> set[tuple[str, int]]:
    pares = set()
    for conteudo in _COLCHETES.findall(resposta):
        for parte in conteudo.split(";"):
            if m := _CITACAO.match(parte):
                pares |= {(m.group(1).strip(), int(p)) for p in re.findall(r"\d+", m.group(2))}
    return pares


@dataclass
class Resposta:
    resposta: str
    fontes: list[dict] = field(default_factory=list)
    ferramentas_usadas: list[str] = field(default_factory=list)


def criar_modelo() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(model=config.MODELO_CHAT, max_retries=6)


def extrair_fontes(resposta: str, trechos: list[dict]) -> list[dict]:
    """Mantém só as fontes citadas na resposta e que vieram de fato da busca.

    As fontes saem dos metadados dos trechos, não do texto do LLM: se o modelo citar uma
    página que a busca não devolveu, a citação é descartada.
    """
    citadas = citacoes(resposta)
    fontes, vistas = [], set()
    for t in trechos:
        chave = (t["documento"], t["pagina"])
        if chave in citadas and chave not in vistas:
            vistas.add(chave)
            fontes.append(
                {"documento": t["documento"], "pagina": t["pagina"], "url": t["url"], "trecho": t["texto"]}
            )
    return fontes


class Agente:
    def __init__(
        self, modelo: BaseChatModel | None = None, buscador: Buscador | None = None, cliente_http=None
    ):
        ferramentas = criar_ferramentas(buscador or Buscador(), cliente_http)
        self.grafo = create_agent(
            modelo or criar_modelo(),
            ferramentas,
            system_prompt=PROMPT_SISTEMA.format(hoje=date.today().strftime("%d/%m/%Y")),
        )

    def perguntar(self, pergunta: str) -> Resposta:
        estado = self.grafo.invoke({"messages": [{"role": "user", "content": pergunta}]})
        mensagens = estado["messages"]

        ferramentas_usadas: list[str] = []
        trechos: list[dict] = []
        for msg in mensagens:
            if isinstance(msg, AIMessage):
                ferramentas_usadas += [c["name"] for c in msg.tool_calls]
            if isinstance(msg, ToolMessage) and msg.name == "buscar_documentos" and msg.artifact:
                trechos += msg.artifact

        texto = mensagens[-1].text if isinstance(mensagens[-1], AIMessage) else ""
        return Resposta(
            resposta=texto,
            fontes=extrair_fontes(texto, trechos),
            ferramentas_usadas=ferramentas_usadas,
        )
