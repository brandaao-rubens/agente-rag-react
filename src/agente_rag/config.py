"""Configurações lidas do ambiente (.env)."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[2]
load_dotenv(RAIZ / ".env")

PASTA_PDFS = RAIZ / "data" / "pdfs"
PASTA_CHROMA = Path(os.getenv("CHROMA_DIR", RAIZ / "data" / "chroma"))
COLECAO = "documentos_ufg"

MODELO_CHAT = os.getenv("MODELO_CHAT", "gemini-2.5-flash")
MODELO_EMBEDDING = os.getenv("MODELO_EMBEDDING", "gemini-embedding-001")

TAMANHO_TRECHO = int(os.getenv("TAMANHO_TRECHO", "1000"))
SOBREPOSICAO_TRECHO = int(os.getenv("SOBREPOSICAO_TRECHO", "200"))
TRECHOS_POR_BUSCA = int(os.getenv("TRECHOS_POR_BUSCA", "5"))

BRASILAPI_URL = "https://brasilapi.com.br/api/feriados/v1/{ano}"
