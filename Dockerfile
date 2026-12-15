# Hugging Face Spaces (Free Docker SDK: 16 GB RAM, 2 vCPU) - Backend Dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    CHROMADB_PERSIST_DIR=/app/chroma_data \
    LANGFUSE_TRACING_ENABLED=False \
    HF_HOME=/app/.cache/huggingface

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user required by Hugging Face Spaces (UID 1000)
RUN useradd -m -u 1000 user \
    && mkdir -p /app/chroma_data /app/logs /app/.cache/huggingface \
    && chown -R user:user /app

COPY --chown=user:user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user backend/ ./backend/
COPY --chown=user:user supabase_schema.sql .

USER user

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD sh -c "curl -f http://localhost:${PORT:-7860}/health || exit 1"

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
