"""As duas ferramentas do agente: busca nos documentos e feriados nacionais da BrasilAPI."""

from datetime import date

import httpx
from langchain_core.tools import BaseTool, tool

from agente_rag import config
from agente_rag.rag import Buscador

_DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


def buscar_feriados(ano: int, cliente: httpx.Client | None = None) -> list[dict]:
    """Chama a BrasilAPI e devolve [{data, nome, dia_semana}]."""
    cliente = cliente or httpx.Client(timeout=10)
    resp = cliente.get(config.BRASILAPI_URL.format(ano=ano))
    resp.raise_for_status()
    feriados = []
    for f in resp.json():
        d = date.fromisoformat(f["date"])
        feriados.append({"data": d.isoformat(), "nome": f["name"], "dia_semana": _DIAS[d.weekday()]})
    return feriados


def criar_ferramentas(buscador: Buscador, cliente_http: httpx.Client | None = None) -> list[BaseTool]:
    @tool(response_format="content_and_artifact")
    def buscar_documentos(consulta: str) -> tuple[str, list[dict]]:
        """Busca trechos nos documentos oficiais da UFG: o Regulamento Geral dos Cursos de
        Graduação (RGCG) e os calendários acadêmicos de 2026 e 2027, incluindo a alteração do
        calendário de 2026. Use para regras (nota, frequência, trancamento, segunda chamada...)
        e datas da UFG (início e fim de semestre, matrícula, eventos, dias letivos).
        Escreva a consulta com as palavras que estariam no documento, incluindo o ano."""
        trechos = buscador.buscar(consulta)
        if not trechos:
            return "Nenhum trecho encontrado.", []
        texto = "\n\n---\n\n".join(
            f"Fonte: {t.citacao()}" + (f" ({t.observacao})" if t.observacao else "") + f"\n{t.texto}"
            for t in trechos
        )
        return texto, [t.para_dict() for t in trechos]

    @tool
    def feriados_nacionais(ano: int, inicio: str | None = None, fim: str | None = None) -> str:
        """Lista os feriados nacionais do Brasil de um ano, com o dia da semana, pela BrasilAPI.
        Opcionalmente filtra por intervalo de datas no formato AAAA-MM-DD (inicio e fim inclusos).
        Use para saber se um feriado nacional cai num período do calendário acadêmico."""
        try:
            feriados = buscar_feriados(ano, cliente_http)
        except httpx.HTTPError as erro:
            return f"Erro ao consultar a BrasilAPI: {erro}"
        if inicio:
            feriados = [f for f in feriados if f["data"] >= inicio]
        if fim:
            feriados = [f for f in feriados if f["data"] <= fim]
        if not feriados:
            return "Nenhum feriado nacional no período."
        return "\n".join(f"{f['data']} ({f['dia_semana']}): {f['nome']}" for f in feriados)

    return [buscar_documentos, feriados_nacionais]
