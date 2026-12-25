# Render Free feasibility · Backend on HOLD

**25 December 2026 update.** See the [replacement image and control worker checks](../release/WORKER_REMEDIATION.md). Earlier results below describe the original builds. Production remains on hold.

**Do not create a service.** No Render account, Neon database, public URL or cloud resources were provisioned. The ₹0 design runs only the static frontend. A `render.yaml` blueprint is intentionally omitted because it could create a public web service with unresolved release blockers.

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
