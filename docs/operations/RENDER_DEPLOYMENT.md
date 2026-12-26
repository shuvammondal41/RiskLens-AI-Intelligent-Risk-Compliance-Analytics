# Render backend preparation · Singapore

**26 December 2026 · review only.** The [Blueprint](../../infra/render/render.yaml) targets a single Free Docker web service from the `prepare/render-backend` branch. Keep automatic sync and automatic deploys off. Review the exact commit before any first sync. No approval for deployment or public business access is implied.

## Demo database

The Singapore database has schema 0017 and pgvector. The [five-minute scenario](../portfolio/DEMO_SCRIPT.md) uses generator 1.1.0, seed 42, 2025 USD and the explicit 2.5% missing-order setting. The single completed import reconciled 120 posted invoices and USD 290,981.7100 in both the ledger and the reporting view. Three invoices lack a purchase order. This count comes from source records. Running a control and reviewing its findings are separate steps.

Dataset `11673181-b530-5812-a46f-69f193e20b9e` has output checksum `c27382c13c19992d535a85543cfd976fa6d7dfd07dea56ee3d097a5323a2ae04`. The import excludes login accounts, policy seeding and ground-truth labels. Keep the independent 100,000-invoice Vercel snapshot unchanged. Do not rerun the import on startup.

## Before a separately authorized trial

1. Review the proposed creation of one Singapore web service. Confirm the repository branch, Free plan, restricted Docker command, no disks, no workers, no database creation and no changes to existing resources. Validate with `render blueprints validate infra/render/render.yaml` where the authenticated CLI is available.
2. Keep the three manual inputs in Render's secret settings. Use the Singapore project's direct Neon hostname for `DB_HOST`, the raw `risklens_app` credential for `DB_PASSWORD` and a fresh 32-byte random secret encoded as 64 lowercase hexadecimal characters for `AUTH_SIGNING_KEY`. Verify the exact project and branch in Neon because region validation alone cannot identify a project. Never supply migration or owner credentials.
3. Keep the [restricted entry point](../../backend/app/render_probe.py). It runs the existing FastAPI lifespan and routes only exact GET requests for liveness and readiness. The image's default command starts the full API and must never substitute for the Blueprint command. No Vercel integration, migrations, training, external inference or jobs run in this trial.
4. After approval and startup, verify HTTPS, the image CA bundle, hostname verification and the direct database connection. Confirm `GET /api/v1/health` returns 200 without touching Neon. Check `GET /api/v1/ready` separately for a 200 after compute wake-up. It checks pgvector and the schema revision. A 503 calls for investigation. Check that `/docs`, `/api/v1/auth/me` and POST requests return 404. Suspend the service if any business route responds or validation fails.

Render ingress would be public, including readiness. Manual readiness requests can wake Neon and consume the free allowance. A local test cannot verify Render-to-Neon TLS, runtime memory, availability or recovery. Keep the full API private and the [release hold](../../RELEASE_READINESS.md) in effect.

## Historical feasibility notes

**25 December 2026 update.** See the [replacement image and control worker checks](../release/WORKER_REMEDIATION.md). Earlier results below describe the original builds. Production remains on hold.

The original feasibility study covered only the local stack and static frontend. The following historical configuration describes the full application. Use the restricted entry point above for any Render trial.

## Local startup measurement

The [Render compute plan](https://render.com/docs/compute-plans) lists 0.1 CPU and 512 MB for a Free web service. [Free service limitations](https://render.com/docs/free) include idle spin-down after 15 minutes, ephemeral local files and 750 shared instance hours per workspace per calendar month. The following Docker Desktop test used **512 MiB**, not a precise reproduction of the hosted limit.

Linux ARM64, checked backend image `0a1cb4b9ca44`, one non-root Uvicorn process, production settings with generated ephemeral secrets, external networking disabled, one loopback health probe. Each run started a new container using an already local image. Times start before process launch and exclude Docker launch and image pull.

| Run | First HTTP 200 in seconds | API RSS KiB at health | API peak RSS KiB | Container peak bytes including probe |
|---|---:|---:|---:|---:|
| 1 | 60.705 | 109312 | 109312 | 101015552 |
| 2 | 60.293 | 109432 | 109432 | 101277696 |
| 3 | 60.499 | 107940 | 109116 | 100798464 |

Linux RSS and cgroup accounting differ for shared pages. Readiness, live database connections, concurrency, model loads, report rendering and workers were outside this probe. These are local measurements only. The script now allows 120 seconds for slow startup.

```sh
docker build -f backend/Dockerfile --target runtime -t risklens-backend:probe .
for run in 1 2 3; do
  docker run --rm -i --network none --memory=512m --memory-swap=512m --cpus=0.1 \
    risklens-backend:probe python - < infra/portfolio/startup.py
done
```

A rebuild can change installed OS packages. Compare IDs against the [image register](../release/verified-security.json). The API starts with lazy database connections. A healthy response alone proves no migration or data access.

## Configuration for a future isolated evaluation

| Setting | Candidate value after security approval |
|---|---|
| Service / root | Docker web service, repository root `.` |
| Dockerfile / context | `./backend/Dockerfile` / `.` |
| Start | `uvicorn app.main:create_app --factory --host 0.0.0.0 --port "$PORT" --workers 1 --no-access-log` through a shell that expands the port |
| Health / database readiness | `/api/v1/health` / `/api/v1/ready` with schema 0017 |
| Runtime | `ENVIRONMENT=production`, `LOG_LEVEL=INFO`, `RAG_PROVIDER=offline`, `RAG_ALLOW_EXTERNAL=false` |
| Database | `DB_HOST` direct hostname, `DB_PORT=5432`, `DB_NAME=risklens`, `DB_USER=risklens_app`, `DB_PASSWORD` from secret store |
| Security | `AUTH_SIGNING_KEY` unique random 32 bytes as 64 lowercase hex characters, `CORS_ORIGINS` JSON array of approved explicit HTTPS origins |
| TLS | `PGSSLMODE=verify-full` and `PGSSLROOTCERT` pointing to an installed trusted CA bundle, verify with psycopg before use |
| Migration task only | `MIGRATION_USER=risklens_owner` and independent `MIGRATION_PASSWORD`, then `alembic upgrade head` with the DB settings required by Settings |

Keep owner secrets out of the runtime. No provider key is required. The production app expects a trusted HTTPS reverse proxy and same-origin client. Setting CORS origins alone will not enable a cross-origin Vercel client. Do not allow arbitrary forwarded headers. Render Free web ingress cannot satisfy this project's current private-only restriction.

## Neon and background processing

[Neon supports pgvector](https://neon.com/docs/extensions/pgvector). Its activation statement matches `infra/postgres/init.sh`. SQLAlchemy uses psycopg and separate migration and application users. The local regression ran against PostgreSQL with pgvector, verified revision 0017 and restored the live data. A hosted Neon handshake, role administration, quotas and migrations were **not tested**.

Use a [direct endpoint](https://neon.com/docs/connect/connection-pooling) for migrations, role provisioning, restore and initial compatibility tests. Verify startup `options` support for the statement timeout, compute wake-up against the three-second connection timeout, TLS validation, least-privilege grants and database size before any trial. Do not run the container bootstrap script blindly on a managed cluster. An authorized owner can check the following on an isolated database.

```sql
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extversion FROM pg_extension WHERE extname = 'vector';
SELECT '[1,0]'::vector <=> '[1,0]'::vector AS cosine_distance;
SELECT version_num FROM alembic_version;
SELECT pg_database_size(current_database());
```

The image includes data and ML dependencies. Control execution uses `python -m app.worker controls`. Anomaly jobs use `python -m app.worker anomalies` and approved model files. Free web hosting does not supply independent always-on workers or durable model storage. A prior full-scale offline control process peaked at 1,680,146,432 bytes. This exceeds a single Free instance budget and is a different workload from API startup. Do not schedule training, 100,000-invoice control runs, recovery-critical background tasks or durable uploads on that plan.

For a future smaller private test, keep one process, offline RAG and a small synthetic database. Verify import dependencies before omitting ML packages, measure loaded RSS, use durable storage for required artifacts and test worker recovery. Keep the full application on a private local stack until [release conditions](../../RELEASE_READINESS.md) are met.
