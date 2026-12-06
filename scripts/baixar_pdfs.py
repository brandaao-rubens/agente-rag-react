"""Baixa de novo os PDFs da UFG listados em agente_rag/documentos.py para data/pdfs/.

Os PDFs já estão no repositório; este script serve para conferir a origem ou atualizar.
Uso: python scripts/baixar_pdfs.py
"""

import httpx

from agente_rag.config import PASTA_PDFS
from agente_rag.documentos import DOCUMENTOS


def main() -> None:
    PASTA_PDFS.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True) as cliente:
        for doc in DOCUMENTOS:
            resp = cliente.get(doc.url)
            resp.raise_for_status()
            if not resp.content.startswith(b"%PDF"):
                raise ValueError(f"{doc.url} não devolveu um PDF")
            (PASTA_PDFS / doc.arquivo).write_bytes(resp.content)
            print(f"{doc.nome}: {len(resp.content) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
