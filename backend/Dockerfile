# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.5.9 AS uv
FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH="/workspace/.venv/bin:$PATH" PYTHONPATH="/workspace/backend:/workspace"
WORKDIR /workspace

FROM base AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./

FROM dependencies AS production-dependencies
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --extra data --extra ml

FROM dependencies AS test-dependencies
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --all-extras

FROM base AS application
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends libgomp1 \
    && apt-get clean && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 risklens && useradd --uid 10001 --gid 10001 --create-home risklens
COPY alembic.ini ./
COPY backend ./backend
COPY data_generation ./data_generation
COPY ml ./ml
COPY rag ./rag
COPY data/policies ./data/policies
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM application AS test
COPY --from=test-dependencies /workspace/.venv /workspace/.venv
COPY pyproject.toml DATA_DICTIONARY.md ./
COPY docs/database-er.mmd ./docs/database-er.mmd
COPY tests ./tests
COPY scripts ./scripts
COPY infra/create_env.py ./infra/create_env.py
USER 10001:10001

FROM application AS runtime
COPY --from=production-dependencies /workspace/.venv /workspace/.venv
USER 10001:10001
