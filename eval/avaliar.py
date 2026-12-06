"""Avalia o agente nas perguntas de eval/perguntas.json e mostra quantas ele acerta.

Uma resposta conta como acerto quando passa nos três critérios:
  1. fatos: cada grupo de fatos-chave tem ao menos uma alternativa na resposta;
  2. fonte: a resposta cita ao menos uma página esperada (fontes vindas dos metadados);
  3. ferramentas: o agente chamou as ferramentas esperadas.
Com --juiz, um LLM também compara a resposta com a resposta esperada. Essa nota sai
separada, porque varia entre execuções.

Uso:
  python eval/avaliar.py              # critérios determinísticos
  python eval/avaliar.py --juiz       # + LLM como juiz
  python eval/avaliar.py --ids 1 12   # só algumas perguntas
"""

import argparse
import json
import re
import time
import unicodedata
from pathlib import Path

from pydantic import BaseModel, Field

PASTA = Path(__file__).parent


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def sem_citacoes(texto: str) -> str:
    """Tira [Documento, p. N] e (BrasilAPI), para que um número de página não conte como fato."""
    return re.sub(r"\[[^\]]*\]|\(BrasilAPI\)", " ", texto)


def contem(resposta: str, alternativa: str) -> bool:
    resp, alt = normalizar(resposta), normalizar(alternativa)
    if alt.isdigit():  # "4" não pode casar com "24"
        return re.search(rf"(?<![\d/,.]){alt}(?!\d|[/,.]\d)", resp) is not None
    return alt in resp


def checar_fatos(resposta: str, fatos: list[list[str]]) -> bool:
    texto = sem_citacoes(resposta)
    return all(any(contem(texto, alt) for alt in grupo) for grupo in fatos)


def checar_fonte(fontes: list[dict], esperadas: list[dict]) -> bool:
    if not esperadas:
        return True
    return any(
        f["documento"] == e["documento"] and f["pagina"] in e["paginas"] for f in fontes for e in esperadas
    )


def checar_ferramentas(usadas: list[str], esperadas: list[str]) -> bool:
    return set(esperadas) <= set(usadas)


class Veredito(BaseModel):
    correta: bool = Field(description="A resposta do agente está correta e completa em relação à esperada?")
    justificativa: str = Field(description="Uma frase explicando o veredito.")


PROMPT_JUIZ = """Você avalia respostas de um assistente sobre a UFG.
Pergunta: {pergunta}
Resposta esperada: {esperada}
Resposta do assistente: {resposta}

A resposta do assistente está correta? Ela pode ter outras palavras e mais detalhes, mas não \
pode contradizer a esperada nem deixar de fora o essencial."""


def julgar(modelo, item: dict, resposta: str) -> Veredito:
    prompt = PROMPT_JUIZ.format(
        pergunta=item["pergunta"], esperada=item["resposta_esperada"], resposta=resposta
    )
    return modelo.with_structured_output(Veredito).invoke(prompt)


def marca(ok: bool) -> str:
    return "✅" if ok else "❌"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--juiz", action="store_true", help="usa também um LLM como juiz")
    parser.add_argument("--ids", type=int, nargs="*", help="avalia só estas perguntas")
    parser.add_argument(
        "--pausa", type=float, default=4, help="segundos entre perguntas (limite do plano gratuito)"
    )
    args = parser.parse_args()

    from agente_rag.agente import Agente, criar_modelo
    from agente_rag.config import MODELO_CHAT

    itens = json.loads((PASTA / "perguntas.json").read_text(encoding="utf-8"))
    if args.ids:
        itens = [i for i in itens if i["id"] in args.ids]

    agente = Agente()
    juiz = criar_modelo() if args.juiz else None
    resultados = []

    for n, item in enumerate(itens):
        if n:
            time.sleep(args.pausa)
        inicio = time.perf_counter()
        r = agente.perguntar(item["pergunta"])
        segundos = time.perf_counter() - inicio

        res = {
            "id": item["id"],
            "categoria": item["categoria"],
            "pergunta": item["pergunta"],
            "resposta": r.resposta,
            "fontes": [f"{f['documento']}, p. {f['pagina']}" for f in r.fontes],
            "ferramentas_usadas": r.ferramentas_usadas,
            "fatos_ok": checar_fatos(r.resposta, item["fatos"]),
            "fonte_ok": checar_fonte(r.fontes, item["fontes"]),
            "ferramentas_ok": checar_ferramentas(r.ferramentas_usadas, item["ferramentas"]),
            "segundos": round(segundos, 1),
        }
        res["acerto"] = res["fatos_ok"] and res["fonte_ok"] and res["ferramentas_ok"]
        if juiz:
            v = julgar(juiz, item, r.resposta)
            res["juiz_ok"], res["juiz_justificativa"] = v.correta, v.justificativa
        resultados.append(res)

        juiz_txt = f" juiz {marca(res['juiz_ok'])}" if juiz else ""
        print(
            f"[{item['id']:>2}] {marca(res['acerto'])}  fatos {marca(res['fatos_ok'])}  "
            f"fonte {marca(res['fonte_ok'])}  ferramentas {marca(res['ferramentas_ok'])}{juiz_txt}"
            f"  ({segundos:.0f}s) {item['pergunta'][:60]}"
        )

    total = len(resultados)

    def soma(chave: str) -> int:
        return sum(r[chave] for r in resultados)

    resumo = {
        "modelo": MODELO_CHAT,
        "total": total,
        "acertos": soma("acerto"),
        "fatos": soma("fatos_ok"),
        "fontes": soma("fonte_ok"),
        "ferramentas": soma("ferramentas_ok"),
        "juiz": soma("juiz_ok") if juiz else None,
    }
    print(f"\nAcertos: {resumo['acertos']}/{total} ({resumo['acertos'] / total:.0%})")
    print(f"  fatos corretos:      {resumo['fatos']}/{total}")
    print(f"  fonte correta:       {resumo['fontes']}/{total}")
    print(f"  ferramentas certas:  {resumo['ferramentas']}/{total}")
    if juiz:
        print(f"  LLM juiz:            {resumo['juiz']}/{total}")

    saida = {"resumo": resumo, "resultados": resultados}
    (PASTA / "resultados.json").write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDetalhes em {PASTA / 'resultados.json'}")


if __name__ == "__main__":
    main()
