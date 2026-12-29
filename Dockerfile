FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.16 /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependências antes do código: só são reinstaladas quando o uv.lock muda.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --compile-bytecode

COPY src ./src

RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
USER app

# O Cloud Run define PORT; o exec faz o servidor receber o sinal de encerramento.
CMD ["sh", "-c", "exec .venv/bin/uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8080} --no-server-header --no-access-log"]
