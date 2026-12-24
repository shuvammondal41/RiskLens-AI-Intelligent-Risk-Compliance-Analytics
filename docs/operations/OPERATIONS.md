# Operate RiskLens AI

Use the production environment files and Compose command in [Deployment](DEPLOYMENT.md). Examples below assume the three `RISK_*_ENV` paths are already exported.

## Health and logs

- Monitor `/api/v1/health` for liveness and `/api/v1/ready` for database, extension and schema readiness. A failed readiness check should remove the service from ingress. Docker reports unhealthy status and does not automatically restart a still-running unhealthy process.
- Review status with `docker compose -f compose.production.yml ps` and use `docker compose -f compose.production.yml logs --tail 100 backend controls-worker`. API and worker messages use JSON and UTC timestamps. Request events include the canonical route, request ID, status and duration. Worker events include the queue and job outcome. Use the request ID to match the relevant audit record. Proxy access logging is disabled. Keep access to logs limited as they may contain actor IDs.
- Alert on sustained readiness failures, repeated worker failure, backlog age, database capacity and backup failures. Docker retains bounded local logs. Export them to restricted centralized storage when you need longer retention. Database audit rows are separate from process logs.
- For a stuck or failed job, inspect persisted history and configured limits. Use the workflow’s retry where available. Stop workers before database maintenance. Their database transactions release locks on disconnect.

## Migration and release procedure

Take and verify a backup. Quiesce writes and stop the old API, frontend and workers in an agreed window. Run `docker compose -f compose.production.yml run --rm migrate alembic current` and then `docker compose -f compose.production.yml run --rm migrate alembic upgrade head` with the new release. Run exactly one migrator per database. For this release the required revision is **0017**. Start the stack and confirm readiness, sign-in and report access. Keep the previous image digests and the pre-release backup. Roll back application images only when the schema is compatible. Otherwise restore to a separate database, reconcile post-backup writes and switch only after verification.

## Back up and restore

For the bundled DB, write a logical PostgreSQL custom-format dump to a private path. Create the backup directory beforehand on storage separate from the database. Check both commands exit successfully before copying the dump into encrypted off-host storage.

```sh
(umask 077; set -C; docker compose -f compose.production.yml exec -T db pg_dump -U risklens_bootstrap -d risklens --format=custom > backups/risklens-release.dump)
docker compose -f compose.production.yml exec -T db pg_restore --list < backups/risklens-release.dump
```

The dump covers app records, stored source/evidence bytes and schema. Role passwords and instance-wide configuration stay in separately protected secret storage. Include approved ML artifacts and their checksums, the release image digests and the database extension version in recovery inventory. Treat dumps as sensitive. For RDS, configure encrypted snapshots and point-in-time recovery to match your recovery objectives. Retain separate logical dumps when portability is required.

For a restore drill, use a different Compose project and untouched volume, with a PostgreSQL/pgvector version compatible with the dump. Initialize the empty bundled database once to recreate roles and extension. Keep app and migration services stopped. The destination database should contain no application schema.

```sh
docker compose -p risklens-restore -f compose.production.yml --profile bundled-db up -d --wait db
docker compose -p risklens-restore -f compose.production.yml exec -T db pg_restore -U risklens_bootstrap -d risklens --exit-on-error --single-transaction < backups/risklens-release.dump
docker compose -p risklens-restore -f compose.production.yml run --rm migrate alembic current
```

Use isolated credentials and a different listener before starting the restored application. Rotate its signing key to invalidate copied sessions. Check readiness, representative counts and financial totals, account access, audit history and evidence downloads. Record recovery time and source data timestamp. Keep the existing production volume intact during a drill.

## Secret rotation

Changing the bootstrap environment does not update passwords in an existing PostgreSQL volume. Coordinate a database password change using a private administrative session, refresh corresponding environment files from the secret store and recreate affected containers. Recreate the API and workers after signing key rotation and expect users to sign in again. Restrict backup and migration credentials to operational identities. Keep browser bundles free of credentials and leave external AI disabled unless approved.

## Recovery evidence from the native release check

The [live harness](../../tests/live_qa.py) used a custom-format dump and a single-transaction restore into a second database with the original cluster roles. The restore matched 120 invoice rows, USD 290,981.7100 gross, 11 published documents, 21 chunks, four role codes, three control exceptions and Alembic revision 0017. It did not validate cross-host key recovery, role recreation, encrypted off-site storage, object-level checksums for every attachment or a recovery time objective. Repeat those checks in staging before production use.

## Image and database change control

The bundled database now builds from `infra/postgres/Dockerfile`. The process starts as postgres. Inspect volume ownership in staging before starting the service and keep a tested backup. Do not let a fresh project name silently substitute an empty database for an existing one. The prior package set used pgvector 0.8.1 and the tested replacement uses 1.0.0. Rehearse logical restore on separate storage, compare extension and collation versions, check vector index integrity, test retrieval and reconcile application totals. Retain the previous stack and data for rollback until the rehearsal succeeds.

Record release image digests after building. Recheck image advisories and compare them with the [review evidence](../release/container-review.json). The review did not approve these images for production.

## Registry 5 and reporting jobs

Drain earlier queue entries before migration. Back up the database and check both source history and saved reports during restore. Run Alembic through 0017. Synthetic file schema 0016 remains valid. Populated identity and snapshot tables prevent destructive downgrades. Restore a verified backup for rollback. Treat report bytes as sensitive and restrict operational exports.

Report rendering runs after the API commits the queue row. Monitor queued age and failed render audit records. Replay the original authorized request with the same key to restart an interrupted queued job. A failed job requires investigation and a new request. If a download becomes stale, review permissions and generate a new scoped artifact. No automatic purge or guaranteed delivery is implied.
