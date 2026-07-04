# Worker image. The Temporal dev server is NOT baked in — run it locally
# (`make server`) or as a separate service.
#
# Build from the repo root:  docker build -f deploy/Dockerfile -t adk-demos-worker .

FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependency layer: cached until pyproject/lock change.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev


FROM python:3.12-slim

RUN useradd --create-home --uid 1000 worker
USER worker
WORKDIR /app

COPY --from=builder --chown=worker:worker /app/.venv /app/.venv
COPY --from=builder --chown=worker:worker /app/src /app/src

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    TEMPORAL_ADDRESS=host.docker.internal:7233

CMD ["python", "-m", "src.worker.run"]
