# syntax=docker/dockerfile:1
# Multi-stage build: build the React frontend, then serve it together with the
# FastAPI backend from one non-root Python container.

FROM node:22-alpine AS frontend-build
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    AUTODOC_DATA_DIR=/app/data \
    AUTODOC_FRONTEND_DIST=/app/frontend/dist \
    AUTODOC_EXAMPLES_DIR=/app/examples \
    DATABASE_URL=sqlite:////app/data/autodoc.db

WORKDIR /app

# git is required for public GitHub imports. No build toolchain is needed.
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 autodoc \
    && useradd --system --uid 10001 --gid autodoc --home-dir /app --shell /usr/sbin/nologin autodoc

COPY pyproject.toml ./
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock

COPY backend/app ./backend/app
COPY cli ./cli
COPY examples ./examples
COPY --from=frontend-build /build/frontend/dist ./frontend/dist

RUN mkdir -p /app/data && chown -R autodoc:autodoc /app

USER autodoc
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
