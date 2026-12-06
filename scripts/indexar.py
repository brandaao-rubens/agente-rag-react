"""Lê os PDFs, divide em trechos, gera os embeddings do Gemini e salva no ChromaDB.

Uso: python scripts/indexar.py
"""

from agente_rag.rag import indexar


def main() -> None:
    print("Indexando documentos...")
    total = indexar()
    print(f"Pronto: {total} trechos salvos no ChromaDB.")


if __name__ == "__main__":
    main()
