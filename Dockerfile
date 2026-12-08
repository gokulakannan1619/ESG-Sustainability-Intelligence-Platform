# Multi-stage unified Dockerfile (Frontend SPA + Flask/Gunicorn API)
# Suitable for Render (Docker), GCP Cloud Run, AWS App Runner / ECS, Azure Container Apps, or Railway.

FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_API_BASE_URL=/api/v1
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=5001

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libpq-dev \
    tesseract-ocr \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY data/ /app/data/
COPY database/ /app/database/
COPY --from=frontend-builder /app/frontend/dist/ /app/backend/app/static_spa/

RUN mkdir -p /app/storage/uploads /app/storage/processed /app/storage/reports /app/vector_store/chroma

WORKDIR /app/backend
EXPOSE 5001

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${PORT}/api/v1/health || exit 1

CMD ["sh", "-c", "python -m flask --app run db upgrade && python -m flask --app run seed-indian-companies && gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120 run:app"]
