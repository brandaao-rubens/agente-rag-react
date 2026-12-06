"""Catálogo dos documentos públicos da UFG usados no RAG.

O `nome` curto é o que aparece nas citações das respostas, por exemplo [RGCG, p. 24].
`alterado_por` lista os documentos que mudam este: a busca consulta os dois juntos.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Documento:
    nome: str
    titulo: str
    arquivo: str
    url: str
    alterado_por: tuple[str, ...] = ()


DOCUMENTOS = [
    Documento(
        nome="RGCG",
        titulo="Regulamento Geral dos Cursos de Graduação (Resolução CEPEC nº 1791/2022)",
        arquivo="Resolucao_CEPEC_2022_1791.pdf",
        url="https://files.cercomp.ufg.br/weby/up/51/o/Resolucao_CEPEC_2022_1791.pdf",
    ),
    Documento(
        nome="Calendário 2026",
        titulo="Calendário Acadêmico e Escolar 2026 (Resolução CEPEC nº 1966/2025)",
        arquivo="Resolucao_CEPEC_2025_1966.pdf",
        url="https://files.cercomp.ufg.br/weby/up/1290/o/Resolucao_CEPEC_2025_1966.pdf",
        alterado_por=("Alteração do Calendário 2026",),
    ),
    Documento(
        nome="Alteração do Calendário 2026",
        titulo="Alteração do Calendário 2026 – suspensão por eleições (Resolução CEPEC nº 2022/2026)",
        arquivo="Resolucao_CEPEC_2026_2022.pdf",
        url="https://files.cercomp.ufg.br/weby/up/1218/o/Resolucao_CEPEC_2026_2022.pdf",
    ),
    Documento(
        nome="Calendário 2027",
        titulo="Calendário Acadêmico e Escolar 2027 (Resolução CEPEC nº 2019/2026)",
        arquivo="SEI_6597372_Resolucao_2019__de_02_de_outubro_de_2026.pdf",
        url="https://files.cercomp.ufg.br/weby/up/90/o/SEI_6597372_Resolucao_2019__de_02_de_outubro_de_2026.pdf",
    ),
]

POR_NOME = {d.nome: d for d in DOCUMENTOS}
