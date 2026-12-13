FROM python:3.12.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /workspace
COPY pyproject.toml alembic.ini ./
COPY DATA_DICTIONARY.md ./
COPY docs/database-er.mmd ./docs/database-er.mmd
COPY backend ./backend
COPY data_generation ./data_generation
COPY ml ./ml
COPY rag ./rag
COPY data/policies ./data/policies
COPY tests ./tests
COPY infra/create_env.py ./infra/create_env.py
RUN pip install --no-cache-dir '.[dev,data]' \
    && useradd --create-home --uid 10001 risklens \
    && chown -R risklens:risklens /workspace
USER risklens
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
