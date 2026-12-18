FROM python:3.14-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EVIDENCELENS_AUTH_DB=/var/lib/evidencelens/accounts.sqlite3

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 evidencelens \
    && useradd --uid 10001 --gid 10001 --no-create-home evidencelens \
    && install -d -o 10001 -g 10001 /var/lib/evidencelens \
    && touch /var/lib/evidencelens/.volume \
    && chown 10001:10001 /var/lib/evidencelens/.volume

COPY analyzer.py analyzer_relations.py main.py auth.py verification.py evidence_checks.py extractive_recovery.py ollama_settings.py hybrid_retrieval.py ./
COPY scripts/reindex_documents.py ./scripts/reindex_documents.py
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
