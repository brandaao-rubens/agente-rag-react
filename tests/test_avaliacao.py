"""Testa os critérios do script de avaliação, para que a nota do README seja confiável."""

import importlib.util
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("avaliar", RAIZ / "eval" / "avaliar.py")
avaliar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(avaliar)


def test_numero_nao_casa_dentro_de_outro_numero():
    assert avaliar.contem("No máximo 4 semestres", "4")
    assert not avaliar.contem("Art. 24 do regulamento", "4")
    assert not avaliar.contem("nota 4,5", "4")
    assert not avaliar.contem("em 04/07", "4")


def test_numero_de_pagina_nao_conta_como_fato():
    assert not avaliar.checar_fatos("Veja o regulamento [RGCG, p. 4].", [["4"]])


def test_fatos_ignoram_acentos_e_maiusculas():
    assert avaliar.checar_fatos("Você será EXCLUÍDO da UFG", [["exclu"]])
    assert avaliar.checar_fatos("Aprovação com 75% e nota 6,0", [["6,0"], ["75%"]])


def test_fonte_e_ferramentas():
    fontes = [{"documento": "RGCG", "pagina": 24}]
    assert avaliar.checar_fonte(fontes, [{"documento": "RGCG", "paginas": [24, 25]}])
    assert not avaliar.checar_fonte(fontes, [{"documento": "RGCG", "paginas": [26]}])
    assert avaliar.checar_fonte([], [])
    assert avaliar.checar_ferramentas(["buscar_documentos", "feriados_nacionais"], ["feriados_nacionais"])
    assert not avaliar.checar_ferramentas(["buscar_documentos"], ["feriados_nacionais"])


def test_conjunto_de_perguntas_bem_formado():
    itens = json.loads((RAIZ / "eval" / "perguntas.json").read_text(encoding="utf-8"))
    assert 10 <= len(itens) <= 15
    assert len({i["id"] for i in itens}) == len(itens)
    for i in itens:
        assert i["pergunta"] and i["resposta_esperada"] and i["fatos"]
