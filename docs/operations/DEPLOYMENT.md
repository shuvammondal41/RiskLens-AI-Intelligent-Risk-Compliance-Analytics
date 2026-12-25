# Deploy RiskLens AI

Use Docker Engine with BuildKit and the Compose plugin. This guide targets a single Linux host with persistent disk. Start with 2 vCPU and 4 GiB RAM for a small synthetic demo and measure before sizing for larger batches. The application uses one PostgreSQL 17 database with pgvector. Python and npm dependency graphs are locked. Build from a reviewed revision and use a release-specific image tag. Record the resolved image digests and promote the tested images for a release.

## Local development from a fresh checkout

```sh
python3 infra/create_env.py
docker compose up --build --wait --wait-timeout 180
docker compose exec backend python -m app.modules.identity.seed --demo --credentials-file /tmp/risklens-demo.json
docker compose exec backend python -m data_generation generate --transactions 120 --departments 2 --employees 12 --vendors 20 --insert-db --output /tmp/risklens-demo-dataset
```

Open <http://localhost:5173>. The credentials file is private and lives inside the backend container. To keep a private copy, run the following once from the checkout. Use an existing administrator to reset the account password if the file is lost.

```sh
(umask 077; set -C; docker compose exec -T backend cat /tmp/risklens-demo.json > .demo-credentials.json)
```

Sign in as the synthetic administrator to inspect transactions, run controls and download CSV. The seeded transactions use calendar year 2025. Docker Compose starts the compiled frontend, PostgreSQL, API and control worker. The first startup applies Alembic through the one-shot migration service. For frontend hot reload, stop the Compose frontend, run `npm ci` and `npm run dev`, and keep the API on loopback port 8000. For native Python tooling, use Python 3.12.13 and `uv sync --locked --all-extras`. The Python environment is separate from the Docker build.

```sh
docker compose exec -T backend cat /tmp/risklens-demo.json | python3 infra/smoke.py --invoice-count 120
docker compose --profile test run --rm --build database-tests
docker compose down
```

Use a fresh demo database for the seed commands. They reject duplicates. `down` preserves the database volume. The integration test service creates and drops isolated test databases and is for development and CI.

## Production configuration

Use `compose.production.yml` with a private configuration directory owned by the service operator. Set its permissions to 0700 and files to 0600. Populate the three files using a password manager or retrieve them from your secret store using the deployment identity. Use unique random credentials and a 32-byte random lowercase hex signing key. Store the runtime and migration database passwords consistently across the files. The application validates secret strength on startup.

| File | Fields |
| --- | --- |
| Runtime | `DB_HOST=db`, `DB_PORT=5432`, `DB_NAME=risklens`, `DB_USER=risklens_app`, `DB_PASSWORD`, `AUTH_SIGNING_KEY`, `CORS_ORIGINS=["https://risklens.example.com"]`. Replace the example with the exact public origin, including a nonstandard port when used. |
| Migration | `MIGRATION_USER=risklens_owner`, `MIGRATION_PASSWORD`. Mounted as a separate environment file only for the migration job. |
| Database bootstrap | `POSTGRES_PASSWORD`, `DB_PASSWORD`, `MIGRATION_PASSWORD`. The two role passwords must match the values above. Needed to initialize the bundled database. |

Compose supplies `ENVIRONMENT=production` and selects offline Copilot. Provider credentials are unnecessary. The browser and API share one HTTPS origin. The production API emits no cross-origin CORS grant, and the origin list is checked by login and session endpoints. Serve the browser and API through the same DNS name and preserve the browser Origin header. Application secrets stay out of browser builds, build arguments, image layers and plaintext logs. Environment secrets are accessible to Docker administrators. Restrict Docker socket access and avoid rendering Compose configuration with secrets to stdout. Use `config --quiet`.

```sh
export RISK_RUNTIME_ENV=/etc/risklens/runtime.env
export RISK_MIGRATION_ENV=/etc/risklens/migrate.env
export RISK_BOOTSTRAP_ENV=/etc/risklens/bootstrap.env
export RISK_RELEASE=release-reviewed-revision
docker compose -f compose.production.yml --profile bundled-db config --quiet
docker compose -f compose.production.yml --profile bundled-db build db backend frontend
docker compose -f compose.production.yml --profile bundled-db up -d --wait db
docker compose -f compose.production.yml run --rm migrate alembic upgrade head
docker compose -f compose.production.yml up -d --wait backend frontend controls-worker
docker compose -f compose.production.yml exec backend python -m app.modules.identity.seed --bootstrap-admin --email operator@example.com
```

Set the administrator email to an address the operator controls. The command reads the password privately from the terminal. The bundled volume uses the PostgreSQL data path and survives container replacement. Preserve its project name and volume during upgrades. API, migration and workers run as UID 10001. Nginx uses UID 101. The bundled image starts directly as postgres (UID 999 on the tested image). Mount a volume writable by that identity. The entrypoint cannot correct ownership on a root-owned bind mount.

To serve approved anomaly models, set `RISK_MODEL_DIR` to an existing private directory with immutable approved artifacts readable by UID 10001. Register the approved bundles using the operator CLI from a task with the same read-only mount, as described in [ML development](../ml-development.md). Start the queue consumer with `docker compose -f compose.production.yml --profile models up -d --wait anomalies-worker`. Review storage and inference capacity before enabling this profile.

## HTTPS edge

The production frontend binds to 127.0.0.1:8080 by default. Terminate HTTPS on a trusted host reverse proxy and pass requests to that loopback listener. Redirect HTTP to HTTPS. Use a valid certificate and modern TLS policy. Forward every path and preserve Host and Origin. The bundled Nginx proxy overwrites upstream scheme to HTTPS, drops untrusted forwarding headers and sends API requests on a private Docker network. Uvicorn accepts the scheme header only from the frontend’s assigned IP. Keep the frontend listener accessible only to a trusted TLS terminator. Set `RISK_EDGE_SUBNET` and `RISK_FRONTEND_IP` together if the defaults overlap existing routes.

Use `/api/v1/health` for process liveness and `/api/v1/ready` for traffic eligibility. Readiness checks database connectivity, pgvector presence and the expected migration revision. Confirm readiness, login, transaction detail and a permitted export through the final HTTPS origin before opening access. Verify HTTP redirect and secure refresh cookie behavior.

## AWS-compatible deployment

1. Prepare a Linux EC2 instance with Docker and encrypted persistent storage. Use an instance role with access limited to the release repository and applicable AWS Secrets Manager secrets. Put database state on persistent storage. Start from the production commands above. Build locally or pull the reviewed image digests from your private registry using a deployment-specific override.
2. For a managed ingress, use an Application Load Balancer HTTPS listener with an ACM certificate for the configured hostname. Restrict the frontend host port to the ALB security group. Set `RISK_EDGE_BIND` to the EC2 private address and register port 8080 with health path `/api/v1/ready`. Keep 5432 and 8000 unpublished. HTTP between ALB and target is confined to the private target network. If your requirements call for encryption on that hop, terminate the HTTPS target connection at a host proxy and retain the loopback frontend binding. [AWS HTTPS listeners](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/create-https-listener.html) · [ALB security groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-update-security-groups.html)
3. For RDS instead of the bundled database, choose a PostgreSQL release with a supported pgvector version and test migrations in staging. Create the application database and extension as the database administrator. Apply the role and schema grants in `infra/postgres/init.sh` once, adapting the bootstrap to RDS by granting the database administrator temporary membership in `risklens_owner` to apply its default privileges. Supply a private bootstrap env-file path for Compose interpolation even though the bundled-db profile stays off. Use the RDS hostname in the runtime file, `PGSSLMODE=verify-full` and `PGSSLROOTCERT=/certs/rds-ca.pem`. Use a Compose override to mount the maintained CA bundle read-only into the API, workers and migrate service. Restrict RDS ingress to the application host security group. [Supported RDS extensions](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-extensions.html) · [RDS certificate verification](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html)

The stock proxy strips forwarded client addresses. Its clients share the application’s 20-attempt login bucket per 15-minute window. For a shared rollout, validate trusted client-address propagation or adjust the application and edge throttles before admitting traffic.

A single EC2 Compose host remains a single point of failure even with RDS. Plan monitoring, restore tests and recovery objectives before onboarding any users.

## Low-cost demonstration

Use the loopback development stack on an existing workstation with synthetic data and offline retrieval. This avoids hosting and AI provider charges. For a remote demo, use an existing private Linux host over VPN or a local SSH port forward, keeping the app port bound to loopback on the host. Use the production HTTPS configuration for shared access and create named accounts. A small host suits sequential walkthroughs. Expect restart downtime, limited concurrent uploads and background jobs, and no model scoring until approved artifacts are installed. An EC2 instance, disk, load balancer, RDS, storage and outbound traffic can each incur charges. No cloud resources have been provisioned for this release preparation.

## Verification

To reproduce the native smoke on a host with a compatible pgserver wheel and Chrome, use a fresh checkout and run:

```sh
uv sync --locked --all-extras --python 3.12.13
uv pip install --python .venv/bin/python pgserver==0.1.4
npm ci
npm run build
PLAYWRIGHT_CHANNEL=chrome .venv/bin/python tests/local_qa.py live
```

The harness starts PostgreSQL on a private Unix socket and exposes the API only on a random loopback port. On macOS, the scientific wheels may need the local OpenMP library path documented in [Test report](../../TEST_REPORT.md).

An earlier clean source export with local changes and no environment files or preinstalled packages completed a locked install using local caches. The production frontend built and passed all five live Chrome journeys with private PostgreSQL 16.2 and pgvector 0.6.2. The earlier clean environment repeated all 990 Python tests available at that point. The native harness also restored a custom dump into a second database and compared the reconciliation values. See [verification](../release/README.md) and [release status](../../RELEASE_READINESS.md).

The subsequent review built development and production layouts from a clean local clone with the working-tree changes applied. Docker 29.10.2 and Compose 5.8.1 on arm64 ran PostgreSQL 17.12, pgvector 1.0.0, Python 3.12.16 and nginx 1.30.9. Both used private loopback ports. See [verification boundaries](../release/REVIEW_REPORT.md) and [image findings](../release/SECURITY_REVIEW.md). Production use remains blocked. The runtime bases use manifest digests. Signed OS repositories supply security updates at build time, so record and promote the tested image digests. Independent rebuilds may vary.

**Existing databases** require a staged upgrade assessment before changing images. The previous bundled image used PostgreSQL 17.8 with pgvector 0.8.1 on a different Debian release. The new tests used fresh volumes. Keep the prior image and volume available for rollback. Validate a logical restore into a separate database, extension compatibility, collation changes, indexes and retrieval results before any cutover. No in-place conversion has been validated.

## Upgrade considerations

**Use a fresh volume for the Alpine PostgreSQL image.** The database user changed
from Debian UID 999 to Alpine UID 70. Do not attach an existing Debian cluster
to this image. Keep the prior volume and image intact, start a separate Compose
project with a new volume and restore a logical backup in isolation. Verify
pgvector, collation and index behavior, role grants and reconciled totals before
any cutover. Roll back by reconnecting the previous stack to its untouched volume.

Drain queued jobs before switching to registry version 6. The new control implementation digest invalidates old queued work. Keep prior successful runs as evidence. Re-evaluate any model relying on the previous label join. The backend and optional anomalies worker mount the same read-only directory at `/models`. Set `RISK_MODEL_DIR` to a trusted operator-controlled directory containing artifact-key subdirectories. Provision it before startup and check read access for UID 10001. Keep credentials and uploaded files outside this directory.

## Final local verification

The [final review](../release/FINAL_AUDIT_REPORT.md) rebuilt the three production images in an isolated copy, applied migrations through 0017, checked worker and service health, and tested anonymous denial on loopback. The 12 expanded live browser scenarios used the compiled frontend, Uvicorn and a disposable PostgreSQL 16.2 cluster. Only the earlier five-case subset was exercised through nginx. Production remains blocked by [image findings](../release/verified-security.json) and outstanding operational checks.
