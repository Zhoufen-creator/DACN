FROM node:22-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
ARG INSTALL_ML=0

COPY pyproject.toml ./
COPY app app
RUN python -m pip install --no-cache-dir --upgrade pip
RUN if [ "$INSTALL_ML" = "1" ]; then \
        apt-get update \
        && apt-get install -y --no-install-recommends libgomp1 \
        && rm -rf /var/lib/apt/lists/* \
        && python -m pip install --no-cache-dir ".[ml]"; \
    else \
        python -m pip install --no-cache-dir .; \
    fi

COPY --from=frontend /frontend/dist ./frontend/dist
COPY migrations migrations
COPY alembic.ini ./
RUN useradd --system --uid 10001 web
USER web
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
