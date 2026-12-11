# Backend image. Build from the project root:  docker build -f infra/backend.Dockerfile .
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Download the embedding model now (into the image) so the first document upload is not slow.
ENV FASTEMBED_CACHE_PATH=/app/.fastembed_cache
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/all-MiniLM-L6-v2', cache_dir='/app/.fastembed_cache')"

COPY backend backend
COPY contracts contracts

ENV STORAGE_DIR=/app/storage
EXPOSE 8000

# 1) create the tables and demo data (safe to repeat)  2) start the API
# Hosting platforms such as Render give the port in $PORT; locally it stays 8000.
CMD ["sh", "-c", "python -m contracts.seed && uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
