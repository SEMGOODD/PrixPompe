FROM python:3.12-slim AS builder

# uv: installeur Python très rapide
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# 1) Les dépendances SEULES, cette couche reste en cache tant que uv.lock ne change pas
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

# 2) Le code (change souvent), seule cette couche est reconstruite
COPY prixpompe ./prixpompe
RUN uv sync --frozen --no-editable

# =====================================================================

FROM python:3.12-slim

RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 app

COPY --from=builder /app/.venv /app/.venv

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER app
WORKDIR /home/app

EXPOSE 8000

CMD ["uvicorn", "prixpompe.api.main:app", "--host", "0.0.0.0", "--port", "8000"]