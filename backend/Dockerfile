# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.5.9@sha256:ba36ea627a75e2a879b7f36efe01db5a24038f8d577bd7214a6c99d5d4f4b20c AS uv
FROM cgr.dev/chainguard/wolfi-base@sha256:0832f44406b8c9adac5783a829e2cae1daa7a7f32f56e61135f13151995385fc AS base
RUN apk upgrade --no-cache && apk add --no-cache python-3.12 libgomp libstdc++ tzdata ca-certificates \
    && addgroup -S -g 10001 risklens && adduser -S -u 10001 -G risklens risklens
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH="/workspace/.venv/bin:$PATH" PYTHONPATH="/workspace/backend:/workspace"
WORKDIR /workspace

FROM base AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON=/usr/bin/python3.12 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./

FROM dependencies AS production-dependencies
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --extra data --extra ml

FROM dependencies AS test-dependencies
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --all-extras

FROM base AS application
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
