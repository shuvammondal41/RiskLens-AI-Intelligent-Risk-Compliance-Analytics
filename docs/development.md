# Development commands

Run from the risklens-ai/ repository root. The source foundation is present; [phase 1 verification](verification-phase-1.md) records what actually ran. Docker/DB/backend runtime acceptance remains unverified on the inspected machine. This is a local development setup, not a production deployment.

## Prerequisites and private configuration

- Python **3.12.13**, Node **24.14.0**, npm, and Docker with Compose v2 supporting `up --wait` and dependency health conditions. The local frontend checks ran on Node 26.0.0, not the pinned container runtime.
- Ports 5173, 8000 and 5432 available. Compose publishes them only on loopback; the database hostname inside containers is `db`.
- The frontend dependency graph is locked in the root package-lock.json. Backend direct/build/dev dependencies are pinned in pyproject.toml; a resolved backend uv.lock is still outstanding because dependency downloads were blocked. Do not describe the backend as fully locked or verified yet.

Create a private .env without displaying passwords:

```bash
python3 infra/create_env.py
```

This reads .env.example, fills three independent random passwords, writes .env with mode 0600 and refuses to overwrite an existing file. If .env already exists, edit it privately rather than rerunning the generator. The checked-in example has empty secret fields; Compose rejects unset/empty passwords. Never commit .env or pass real provider keys to the frontend.

DB_PASSWORD is for `risklens_app`, MIGRATION_PASSWORD for `risklens_owner`, and POSTGRES_PASSWORD for the bootstrap administrator. Database/role names in Compose and init.sh are fixed development names. The local Pydantic settings use the same values, with DB_HOST=localhost; Compose overrides the host to db. CORS_ORIGINS is a JSON array of exact origins, applied only in development.

## Start, inspect and stop with Docker

```bash
docker compose config --quiet
docker compose up --build --wait --wait-timeout 180
docker compose ps
docker compose logs --tail 100 backend frontend
```

Compose starts PostgreSQL, runs the one-shot migration task, starts the API after migration success, and starts the frontend after API readiness. Only three services persist; `migrate` exits after success. PostgreSQL data lives in the named postgres_data volume. No Redis, Kafka, Kubernetes, MLflow or worker service is started in this phase.

Open the [workspace](http://localhost:5173/), [sign-in page](http://localhost:5173/sign-in) or [public connection check](http://localhost:5173/status). In development, Swagger is at http://localhost:8000/docs and OpenAPI is at http://localhost:8000/openapi.json. Use the configured `localhost` origin for browser login.

For a new local demonstration database only, use the explicit seed after the migration task succeeds. The backend creates the private credentials file exclusively. Protect the local copy and never include it in reports or screenshots.

```bash
docker compose exec backend python -m app.modules.identity.seed --demo
```

The generated file is `/workspace/.demo-credentials.json` in the running backend container. For host development with an installed backend and migrated database, use `.venv/bin/python -m app.modules.identity.seed --demo` from the repository root instead. Choose one method. Each account needs data in scope before report pages can show records. See [workspace navigation and data requirements](application-shell.md).

```bash
curl --fail http://localhost:8000/api/v1/health
curl --fail http://localhost:8000/api/v1/ready
curl --fail http://localhost:8000/docs
curl --fail http://localhost:5173/api/v1/health
docker compose exec db pg_isready -U risklens_bootstrap -d risklens
```

Health is API liveness. Readiness requires a working PostgreSQL query, the vector extension and the expected Alembic revision, otherwise 503 with a safe error envelope. The UI calls health through Vite's same-origin /api proxy; a successful health check alone does not prove database readiness. Swagger HTML references CDN assets, which need network access to render its interactive UI.

```bash
# Stop containers and network; retain the database volume.
docker compose down

# Rebuild source/dependencies and restart, retaining database records.
docker compose up --build --wait --wait-timeout 180

# Force fresh image builds if cache invalidation is needed.
docker compose build --no-cache
docker compose up --wait --wait-timeout 180
```

Do not use `down --volumes` as a routine stop command: it deletes the database. Bootstrap SQL runs only when the volume is first initialized. Editing passwords in .env does not rotate credentials inside an existing database; rotate roles deliberately or use a separate disposable database for experiments. Source is copied into images, so rebuild after edits. The frontend image also checks the production build but serves Vite for this development stack; it is not a production web server.

## Migrations

```bash
docker compose run --rm migrate alembic current
docker compose run --rm migrate alembic upgrade head
```

0001 establishes vector/the version ledger, 0002 defines 40 application tables, 0003 seeds four role codes, and 0004 adds an owner-scoped confirmed synthetic reset guard. init.sh provisions separate bootstrap, owner, runtime and read-only DB roles. Runtime lacks schema CREATE/ledger writes; 0002 narrows history/version update privileges and adds ready-source guards. Source is documented in DATABASE_SCHEMA.md; live execution remains unverified.

Use the opt-in task for clean-database upgrade/rollback/re-upgrade checks. It creates and drops a generated-name disposable DB rather than downgrading the application database:

```bash
docker compose --profile test run --rm database-tests
```

0002 downgrade destroys all application tables/data; use it only in the disposable test. 0001 retains vector. Readiness now requires 0004. For populated deployments use reviewed forward repair and backups. The test task alone receives bootstrap credentials; never run it against production.

## Tests and frontend build

```bash
docker compose run --rm backend python -m pytest -m 'not integration'
docker compose --profile test run --rm database-tests
npm ci
npm run lint
npm test
npm run build
./node_modules/.bin/playwright install --only-shell chromium
npm run test:e2e
```

Playwright starts Vite on port 5173. The browser tests require Python 3.12 to read the repository’s permission map and intercept only their test browser's API requests with synthetic responses. Set `PYTHON=.venv/bin/python` if needed. For an already running Vite server and an installed Chrome, use `PLAYWRIGHT_CHANNEL=chrome PLAYWRIGHT_EXTERNAL_SERVER=1 npm run test:e2e`. Test discovery alone can be checked with `npm run test:e2e -- --list`. The [verification record](verification-shell.md) distinguishes browser fixtures from live API tests.

The ordinary backend run skips real PostgreSQL integrity tests unless RUN_DB_TESTS=1; migration lifecycle testing additionally requires RUN_MIGRATION_TESTS=1 and a privileged disposable-DB configuration. The test profile supplies both. Unit readiness tests use mocked sessions and are not DB evidence. All integration tests use PostgreSQL/pgvector, never SQLite. Dependency-free environment/source checks are also available:

```bash
python3 tests/test_env_setup.py
python3 tests/test_schema_source.py
```

## Optional host development

Install dependencies into the project virtual environment, not a global interpreter:

```bash
uv venv --python 3.12.13
uv pip install --python .venv/bin/python '.[dev]'
```

Once package access is available, resolve and review the backend lockfile before declaring phase 1 reproducible:

```bash
uv lock
uv sync --locked --extra dev
```

Start the containerized database and apply migrations, then use two terminals:

```bash
docker compose up -d --wait db
docker compose run --rm migrate alembic upgrade head

# Terminal 1, from repository root; reads the ignored root .env.
.venv/bin/uvicorn app.main:create_app --factory --app-dir backend --reload --host 127.0.0.1 --port 8000 --no-access-log

# Terminal 2, from repository root.
npm run dev --workspace frontend -- --host localhost
```

Local migrations and checks can also use the .env credentials:

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m pytest -m 'not integration'
RUN_DB_TESTS=1 .venv/bin/python -m pytest -m integration
.venv/bin/ruff check backend tests/backend infra/create_env.py tests/test_env_setup.py tests/test_schema_source.py
.venv/bin/ruff format --check backend tests/backend infra/create_env.py tests/test_env_setup.py tests/test_schema_source.py
.venv/bin/mypy
```

Ctrl-C stops host development servers; `docker compose down` stops the database/containers. Vite defaults API_PROXY_TARGET to http://127.0.0.1:8000; Compose uses http://backend:8000. This is a server-side proxy setting, not a browser secret. `npm run preview` checks static build output but does not configure a production API reverse proxy; use `npm run dev` for the documented connectivity workflow.

## CI and known limits

`.github/workflows/ci.yml` defines static and unit checks, frontend install, lint, tests and build, Chromium shell journeys, a repository secret scan and Compose database and migration checks. GitHub Actions execution and the clean backend and container builds remain open gates. See [project plan](../PROJECT_PLAN.md) and [shell verification](verification-shell.md).

Implementation references: [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/), [Vite runtime requirements](https://vite.dev/guide/), and [shadcn Tailwind v4 setup](https://ui.shadcn.com/docs/tailwind-v4). Backend package availability was checked against public package metadata; availability is not proof of a resolved compatible dependency graph.

Generator installation/commands, date/rate configuration, protected labels and confirmed scoped reset are documented in [DATA_GENERATION.md](../DATA_GENERATION.md). Install `.[dev,data]` for its full dependencies. Local qualified test evidence is in [generation verification](verification-generation.md); PostgreSQL loading remains unverified.

Control slice: migrate through current head 0007 (0005 introduced controls) and follow [control commands](controls.md) for the existing-package worker, focused tests, queue API and offline evaluation. No Redis or separate worker image is required. Business endpoints remain locked pending trusted authentication; API/SQL execution was not verified locally.

Data quality staging uses migration 0006. Run `docker compose run --rm migrate` after reviewing migrations; rollback is disposable-test-only because uploads/reports/reviews are evidence. Commands, raw-file HTTP examples and the Python-only sample workflow are in [DATA_QUALITY.md](../DATA_QUALITY.md). Business uploads currently deny access until authentication is integrated. Focused checks: `.venv/bin/python -m pytest tests/governance -q`; explicit scale run: `RUN_QUALITY_SCALE=1 QUALITY_REPORT=reports/generated/my-quality-scale.json .venv/bin/python -m pytest tests/governance/test_scale.py -q` (exclusive output, new path).

ML source migration head is now 0007; run `docker compose run --rm migrate` after dependencies/Compose are available. See [ML training, registry and worker commands](ml-development.md), [actual evaluation](../ML_MODEL_EVALUATION.md) and [model card](../MODEL_CARD.md). Prior phase commands/evidence remain historical. No ML service is added to Compose automatically.

Enterprise risk readiness/source head is now 0008. See [ERM development commands](enterprise-risk.md), [methodology](../RISK_METHODOLOGY.md), and [actual verification](verification-enterprise-risk.md). Relevant pure tests: `.venv/bin/python -m pytest tests/erm -q`. Backend/CORS now permits PUT for validated full-profile edits; no frontend business UI was added.

Audit workflow readiness head is now 0009; standard migration command remains `docker compose run --rm migrate`. [Workflow/sample commands](../AUDIT_WORKFLOW.md) and [audit verification](verification-audit-workflow.md) describe bounded attachments and the separate unavailable PostgreSQL gate. No service was added to Compose.

## AI model governance

Migration head is now **0012**. [AI_GOVERNANCE.md](../AI_GOVERNANCE.md) supplies lifecycle/registry/card/drift/issue contracts, [model card template](../reports/templates/model-card.md) and reproducible demo commands. Run `python -m ml.governance_demo --seed 42 --rows 2000 --output-dir reports/generated/my-new-drift-run` for private synthetic feature CSV/report artifacts; choose a fresh directory. `pytest tests/model_governance -q` covers pure rules. In a complete backend environment run `alembic upgrade head`, the real model-governance/database integration gates and strict mypy. Legacy approved versions now need explicit enrollment/review before inference; direct operator approve/retire commands are disabled. No migration/HTTP workflow was executed locally in this phase.
