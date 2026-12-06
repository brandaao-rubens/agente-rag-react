FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY pyproject.toml ./
COPY src ./src
# -e: o pacote fica em /app/src e acha data/ pelo caminho relativo
RUN pip install --no-cache-dir -e .

COPY data/pdfs ./data/pdfs
COPY scripts ./scripts

EXPOSE 8000
# Na primeira vez, cria o banco vetorial; depois só sobe a API.
CMD ["sh", "-c", "[ -f data/chroma/chroma.sqlite3 ] || python scripts/indexar.py; uvicorn agente_rag.api:app --host 0.0.0.0 --port 8000"]
